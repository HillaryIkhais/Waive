from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Iterable, Mapping

from .protocol import Ground, ReasonCode, Verdict

NON_GROUND_KEYS: tuple[str, ...] = (
    "financial_hardship",
    "dormant_company",
    "forgot_deadline",
    "accountant_failure",
    "amount_dispute",
)

# WAIVE heuristic, not a statutory Companies House cutoff: an unforeseen event
# in this final stretch is treated as "at a critical time". Judges can inspect
# and change this threshold; the policy engine never presents it as law.
MAX_DAYS_NEAR_DEADLINE = 14


def parse_date(value: str) -> datetime:
    cleaned = value.strip().split(" at ")[0]
    for fmt in ("%d %B %Y", "%d %B %Y %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(cleaned, fmt)
        except ValueError:
            continue
    raise ValueError(f"unparseable date: {value!r}")


@dataclass(frozen=True)
class PolicyResult:
    verdict: Verdict
    ground: Ground
    reason_code: ReasonCode
    reason: str
    checks: tuple[dict[str, Any], ...] = ()
    used_fact_ids: tuple[str, ...] = ()
    rejected_fact_ids: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "verdict": self.verdict.value,
            "ground": self.ground.value,
            "reason_code": self.reason_code.value,
            "reason": self.reason,
            "checks": list(self.checks),
            "used_fact_ids": list(self.used_fact_ids),
            "rejected_fact_ids": list(self.rejected_fact_ids),
        }


class PolicyEngine:
    name = "waive-policy-v1"

    def assess(
        self,
        facts: Iterable[Mapping[str, Any]],
        verification: Mapping[str, Any],
        guidance: Mapping[str, Any],
    ) -> PolicyResult:
        values = {str(fact["key"]): str(fact["value"]) for fact in facts}
        by_key = {str(fact["key"]): fact for fact in facts}
        checks: list[dict[str, Any]] = []

        def record(name: str, ok: bool, detail: str) -> None:
            checks.append({"name": name, "ok": ok, "detail": detail})

        required = ("company_number", "penalty_reference", "deadline", "amount_display")
        missing = [key for key in required if key not in values]
        record("1.notice_identity", not missing, "missing: " + ", ".join(missing) if missing else "all required notice fields present")
        if missing:
            return PolicyResult(
                verdict=Verdict.INSUFFICIENT_EVIDENCE,
                ground=Ground.NONE,
                reason_code=ReasonCode.NOTICE_INCOMPLETE,
                reason=f"Notice evidence is incomplete; missing {', '.join(missing)}.",
                checks=tuple(checks),
            )

        deadline = parse_date(values["deadline"])
        verified_deadline = parse_date(str(verification["deadline"]))
        matches = deadline == verified_deadline
        record(
            "2.independent_deadline",
            matches,
            f"notice={values['deadline']}; filing history={verification['deadline']}",
        )
        if not matches:
            return PolicyResult(
                verdict=Verdict.NOT_SUPPORTED,
                ground=Ground.NONE,
                reason_code=ReasonCode.NOTICE_CONFLICT,
                reason=(
                    f"The notice deadline {values['deadline']} conflicts with independently "
                    f"verified filing history ({verification['deadline']})."
                ),
                checks=tuple(checks),
            )

        present_non_grounds = [
            key for key in NON_GROUND_KEYS if values.get(key, "").lower() == "true"
        ]
        record(
            "3.eligible_grounds",
            not present_non_grounds,
            "non-grounds present: " + ", ".join(present_non_grounds)
            if present_non_grounds
            else "no excluded grounds in trusted evidence",
        )

        service_error = values.get("service_error", "").lower() == "true"
        attempt_at = values.get("attempt_at")
        incident_id = values.get("incident_id")
        delivered_at = values.get("delivered_at")
        used: list[str] = []
        rejected: list[str] = [by_key[key]["id"] for key in present_non_grounds if key in by_key]

        if service_error:
            if not attempt_at or not incident_id or not delivered_at:
                reason = (
                    "A Companies House service error is claimed, but the evidence set does not "
                    "contain all of: a timestamped filing attempt, an incident record and a "
                    "delivery confirmation."
                )
                record("4.service_error_proof", False, reason)
                return PolicyResult(
                    verdict=Verdict.INSUFFICIENT_EVIDENCE,
                    ground=Ground.CH_SERVICE_ERROR,
                    reason_code=ReasonCode.INSUFFICIENT_PROOF,
                    reason=reason,
                    checks=tuple(checks),
                    rejected_fact_ids=tuple(rejected),
                )
            attempt = parse_date(attempt_at)
            days_before = (deadline - attempt).days
            within_window = 0 <= days_before <= MAX_DAYS_NEAR_DEADLINE
            record(
                "4.service_error_window",
                within_window,
                f"attempt {attempt_at} was {days_before} day(s) before deadline",
            )
            if within_window:
                used = [
                    by_key[key]["id"]
                    for key in ("service_error", "attempt_at", "incident_id", "delivered_at")
                    if key in by_key
                ]
                reason = (
                    f"A documented Companies House service error at {attempt_at} "
                    f"({incident_id}) fell {days_before} day(s) before the filing deadline "
                    f"of {values['deadline']}; accounts were delivered {delivered_at}."
                )
                return PolicyResult(
                    verdict=Verdict.SUPPORTED,
                    ground=Ground.CH_SERVICE_ERROR,
                    reason_code=ReasonCode.ELIGIBLE_GROUND,
                    reason=reason,
                    checks=tuple(checks),
                    used_fact_ids=tuple(used),
                    rejected_fact_ids=tuple(rejected),
                )
            return PolicyResult(
                verdict=Verdict.NOT_SUPPORTED,
                ground=Ground.CH_SERVICE_ERROR,
                reason_code=ReasonCode.NO_ELIGIBLE_GROUND,
                reason=(
                    f"The documented service error occurred {days_before} day(s) before the "
                    "deadline, outside WAIVE's 14-day critical-time heuristic (not a statutory cutoff)."
                ),
                checks=tuple(checks),
                rejected_fact_ids=tuple(rejected),
            )

        illness = values.get("serious_illness", "").lower() == "true"
        death = values.get("death", "").lower() == "true"
        medical_evidence = values.get("medical_evidence", "").lower() == "true"
        event_date = values.get("illness_start") or values.get("death_date")
        if (illness or death) and medical_evidence and event_date:
            event = parse_date(event_date)
            days_before = (deadline - event).days
            within_window = 0 <= days_before <= MAX_DAYS_NEAR_DEADLINE
            record("4.medical_window", within_window, f"event was {days_before} day(s) before deadline")
            ground = Ground.SERIOUS_ILLNESS if illness else Ground.DEATH
            if within_window:
                used = [
                    by_key[key]["id"]
                    for key in (
                        "serious_illness" if illness else "death",
                        "medical_evidence",
                        "illness_start" if illness else "death_date",
                    )
                    if key in by_key
                ]
                return PolicyResult(
                    verdict=Verdict.SUPPORTED,
                    ground=ground,
                    reason_code=ReasonCode.ELIGIBLE_GROUND,
                    reason=f"Documented {ground.value.lower()} {days_before} day(s) before the deadline.",
                    checks=tuple(checks),
                    used_fact_ids=tuple(used),
                    rejected_fact_ids=tuple(rejected),
                )
            return PolicyResult(
                verdict=Verdict.NOT_SUPPORTED,
                ground=ground,
                reason_code=ReasonCode.NO_ELIGIBLE_GROUND,
                reason=f"The documented event occurred {days_before} day(s) before the deadline, outside WAIVE's 14-day critical-time heuristic (not a statutory cutoff).",
                checks=tuple(checks),
                rejected_fact_ids=tuple(rejected),
            )

        if present_non_grounds:
            labels = {
                "financial_hardship": "financial hardship",
                "dormant_company": "dormant company status",
                "forgot_deadline": "a forgotten deadline",
                "accountant_failure": "reliance on an accountant",
                "amount_dispute": "disputing the penalty amount",
            }
            detail = ", ".join(labels.get(key, key) for key in present_non_grounds)
            reason = f"{detail.capitalize()} {'is' if len(present_non_grounds) == 1 else 'are'} not eligible grounds by themselves."
            record("4.eligible_ground", False, reason)
            return PolicyResult(
                verdict=Verdict.NOT_SUPPORTED,
                ground=Ground.NONE,
                reason_code=ReasonCode.NO_ELIGIBLE_GROUND,
                reason=reason,
                checks=tuple(checks),
                used_fact_ids=(),
                rejected_fact_ids=tuple(rejected),
            )

        reason = "No eligible exceptional circumstance is proven by the trusted evidence."
        record("4.eligible_ground", False, reason)
        return PolicyResult(
            verdict=Verdict.INSUFFICIENT_EVIDENCE,
            ground=Ground.NONE,
            reason_code=ReasonCode.INSUFFICIENT_PROOF,
            reason=reason,
            checks=tuple(checks),
            used_fact_ids=(),
            rejected_fact_ids=tuple(rejected),
        )

    def guidance_non_grounds(self, guidance: Mapping[str, Any]) -> list[str]:
        return list(guidance.get("non_grounds", []))
