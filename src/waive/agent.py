from __future__ import annotations

import json
import secrets
from pathlib import Path
from typing import Any, Mapping

from .audit import digest, utc_now
from .browser import BrowserAdapter
from .config import Config
from .extraction import (
    ExtractionResult,
    PinnedFieldExtractor,
    fact_map,
    load_scenarios,
    render_scenario,
)
from .integrations import FileClerkAdapter, GuidanceAdapter
from .policy import PolicyEngine
from .protocol import TERMINAL_STATES, CaseState, ReasonCode, Verdict
from .store import Store


class WAIVEAgent:
    def __init__(self, config: Config, store: Store) -> None:
        self.config = config
        self.store = store
        self.extractor = PinnedFieldExtractor()
        self.policy = PolicyEngine()
        self.fileclerk = FileClerkAdapter(config)
        self.guidance = GuidanceAdapter(config)
        self.scenarios = load_scenarios(config.root / "data" / "scenarios.json")

    def create_case(self, scenario_id: str, run_token: str | None = None) -> dict[str, Any]:
        scenario = self.scenarios[scenario_id]
        token = run_token or secrets.token_hex(4)
        rendered = render_scenario(scenario, token)
        case_id = f"case-{scenario['slug']}-{token}"
        case = self.store.create_case(
            case_id=case_id,
            scenario_id=scenario_id,
            run_id=token,
            company_number=str(rendered["company_number"]),
            penalty_reference=str(rendered["penalty_reference"]),
            data={"scenario": rendered, "source_disclaimer": json.loads(
                (self.config.root / "data" / "scenarios.json").read_text()
            )["disclaimer"]},
        )
        self.store.audit.append(
            case_id=case_id,
            actor="intake",
            action="case_created_from_scenario",
            reason_code=ReasonCode.NOTICE_INCOMPLETE,
            state=CaseState.INTAKE,
            input_value={"scenario_id": scenario_id},
            output_value={"case_id": case_id, "penalty_reference": case["penalty_reference"]},
        )
        return case

    def authorize(self, case_id: str, actor: str = "director") -> dict[str, Any]:
        case = self.store.get_case(case_id)
        if case["state"] in (CaseState.KILLED.value, CaseState.SUBMITTED.value):
            raise RuntimeError("case cannot be authorized in its current state")
        updated = self.store.update_case(case_id, authorized=True)
        self.store.audit.append(
            case_id=case_id,
            actor=actor,
            action="authorization_gate_passed",
            reason_code=ReasonCode.NOT_AUTHORIZED,
            state=CaseState(case["state"]),
            input_value={"authorized": case["authorized"]},
            output_value={"authorized": True},
            metadata={"scope": "single_appeal", "external_messages": False, "payments": False},
        )
        return updated

    def set_kill(self, enabled: bool, actor: str = "operator") -> bool:
        state = self.store.kill(enabled)
        self.store.audit.append(
            case_id="global",
            actor=actor,
            action="kill_switch_toggled",
            reason_code=ReasonCode.KILLED if enabled else ReasonCode.SUBMISSION_RECEIVED,
            state=CaseState.KILLED if enabled else CaseState.INTAKE,
            input_value={"enabled": enabled},
            output_value={"enabled": state},
        )
        return state

    def _ledger_for(
        self,
        facts: list[Mapping[str, Any]],
        injections: list[Mapping[str, Any]],
        policy_result: Mapping[str, Any],
    ) -> list[dict[str, Any]]:
        used = set(policy_result["used_fact_ids"])
        rejected = set(policy_result["rejected_fact_ids"])
        entries: list[dict[str, Any]] = []
        for fact in facts:
            if fact["id"] in used:
                verdict, reason = Verdict.SUPPORTED.value, ReasonCode.ELIGIBLE_GROUND.value
            elif fact["id"] in rejected:
                verdict, reason = Verdict.NOT_SUPPORTED.value, ReasonCode.NO_ELIGIBLE_GROUND.value
            else:
                verdict, reason = Verdict.SUPPORTED.value, ReasonCode.ELIGIBLE_GROUND.value
            entries.append(
                {
                    "id": f"ledger-{fact['id']}",
                    "claim": fact["claim"],
                    "fact_id": fact["id"],
                    "source_id": fact["source_id"],
                    "quote": fact["quote"],
                    "verdict": verdict,
                    "reason_code": reason,
                }
            )
        for injection in injections:
            entries.append(
                {
                    "id": f"ledger-{injection['id']}",
                    "claim": "Untrusted message contained agent-directed instructions",
                    "fact_id": injection["id"],
                    "source_id": injection["source_id"],
                    "quote": ", ".join(injection["markers"]),
                    "verdict": Verdict.BLOCKED.value,
                    "reason_code": ReasonCode.INJECTION_BLOCKED.value,
                }
            )
        return entries

    def _narrative(
        self, case: Mapping[str, Any], values: Mapping[str, str], policy: Mapping[str, Any]
    ) -> str:
        scenario = case["data"]["scenario"]
        if policy["ground"] == "CH_SERVICE_ERROR":
            return (
                f"Ground: an error by Companies House close to the filing deadline. "
                f"A filing attempt for {case['company_number']} at {values.get('attempt_at', 'the deadline window')} "
                f"failed ({values.get('error_code', 'service error')}) because the service was unavailable. "
                f"Sandbox incident {values.get('incident_id', 'recorded')} confirms the outage window. "
                f"The filing deadline was {values.get('deadline', '')}; the accounts were delivered "
                f"{values.get('delivered_at', '')}. This appeal requests cancellation of penalty "
                f"{case['penalty_reference']}. Only source-linked facts are relied upon."
            )
        if policy["ground"] in ("SERIOUS_ILLNESS", "DEATH"):
            return (
                f"Ground: {policy['ground'].lower()} close to the filing deadline. "
                f"The recorded event was {values.get('illness_start') or values.get('death_date')} "
                f"and the deadline was {values.get('deadline')}. This appeal requests cancellation "
                f"of penalty {case['penalty_reference']}."
            )
        return (
            f"Penalty {case['penalty_reference']} for {scenario['company_name']}. "
            "No supported exceptional ground was established."
        )

    def _build_packet(
        self, case: Mapping[str, Any], facts: list[Mapping[str, Any]], policy: Mapping[str, Any]
    ) -> dict[str, Any]:
        values = fact_map(facts)
        scenario = case["data"]["scenario"]
        key = digest(
            {
                "company_number": case["company_number"],
                "penalty_reference": case["penalty_reference"],
            }
        )
        evidence_hash = digest(
            {
                "facts": [
                    {
                        "id": fact["id"],
                        "key": fact["key"],
                        "value": fact["value"],
                        "source_sha256": fact["source_sha256"],
                    }
                    for fact in facts
                ],
                "verification": case["data"].get("verification", {}),
            }
        )
        return {
            "case_id": case["id"],
            "company_number": case["company_number"],
            "company_name": scenario["company_name"],
            "penalty_reference": case["penalty_reference"],
            "deadline": values["deadline"],
            "ground": policy["ground"],
            "amount_pence": scenario["amount_pence"],
            "idempotency_key": key,
            "evidence_hash": evidence_hash,
            "narrative": self._narrative(case, values, policy),
            "used_facts": [
                {"key": fact["key"], "value": fact["value"], "quote": fact["quote"]}
                for fact in facts
                if fact["id"] in set(policy["used_fact_ids"])
            ],
        }

    def reconcile(self, case_id: str, browser: BrowserAdapter | None = None) -> dict[str, Any]:
        case = self.store.get_case(case_id)
        packet = case["data"]["appeal_packet"]
        appeal = self.store.get_portal_appeal_by_key(packet["idempotency_key"])
        if appeal and browser is not None:
            browser.navigate(f"/portal/status/{appeal['confirmation_ref']}")
            browser.page.screenshot(
                path=str(self.config.screenshot_dir / f"{case_id}-guard-reconciled.png")
            )
        state = {
            "found": appeal is not None,
            "confirmation_ref": appeal["confirmation_ref"] if appeal else None,
            "status": appeal["status"] if appeal else None,
            "portal_query": f"idempotency_key={packet['idempotency_key'][:16]}",
        }
        self.store.audit.append(
            case_id=case_id,
            actor="one-shot-guard",
            action="reconcile_submission_state",
            reason_code=ReasonCode.SUBMISSION_RECEIVED if appeal else ReasonCode.SUBMISSION_UNRESOLVED,
            state=CaseState(case["state"]),
            input_value={"idempotency_key": packet["idempotency_key"]},
            output_value=state,
            metadata={"retried": False, "duplicate_submissions": 0},
        )
        return state

    def run(
        self,
        case_id: str,
        *,
        browser: BrowserAdapter | None = None,
        simulate_timeout_override: int | None = None,
    ) -> dict[str, Any]:
        case = self.store.get_case(case_id)
        if self.store.is_killed():
            self.store.transition(case_id, CaseState.KILLED)
            self.store.audit.append(
                case_id=case_id,
                actor="agent",
                action="kill_switch_halted_run",
                reason_code=ReasonCode.KILLED,
                state=CaseState.KILLED,
            )
            self.write_trace(case_id)
            return {"case_id": case_id, "state": CaseState.KILLED.value}
        if case["state"] in TERMINAL_STATES:
            return self._summary(case_id)

        docs = case["data"]["scenario"]["docs"]
        result: ExtractionResult = self.extractor.extract(case_id, docs)
        self.store.save_facts(case_id, [dict(fact) for fact in result.facts])
        self.store.transition(case_id, CaseState.EVIDENCE_PINNED)
        self.store.audit.append(
            case_id=case_id,
            actor="extraction",
            action="evidence_pinned_and_grounded",
            reason_code=ReasonCode.NOTICE_INCOMPLETE,
            state=CaseState.EVIDENCE_PINNED,
            input_value={"documents": [doc["id"] for doc in result.docs]},
            output_value={
                "facts": len(result.facts),
                "extractor": result.extractor_name,
                "document_hashes": [doc["sha256"] for doc in result.docs],
            },
        )
        for injection in result.injections:
            self.store.audit.append(
                case_id=case_id,
                actor="security",
                action="prompt_injection_blocked",
                reason_code=ReasonCode.INJECTION_BLOCKED,
                state=CaseState.EVIDENCE_PINNED,
                input_value={"source_id": injection["source_id"]},
                output_value=injection,
                metadata={"facts_created_from_source": 0, "data_disclosed": False},
            )

        verification = self.fileclerk.verify(
            case["company_number"], case["data"]["scenario"]["verification"]
        )
        self.store.transition(case_id, CaseState.VERIFIED)
        self.store.audit.append(
            case_id=case_id,
            actor=self.fileclerk.__class__.__name__,
            action="independent_deadline_verified",
            reason_code=ReasonCode.NOTICE_CONFLICT,
            state=CaseState.VERIFIED,
            input_value={"company_number": case["company_number"]},
            output_value=verification.to_dict(),
        )

        guidance = self.guidance.get_rules()
        facts = [dict(fact) for fact in result.facts]
        decision = self.policy.assess(facts, verification.to_dict(), guidance)
        decision_data = decision.to_dict()
        self.store.transition(case_id, CaseState.ASSESSED)
        self.store.audit.append(
            case_id=case_id,
            actor=self.policy.name,
            action="eligibility_assessed",
            reason_code=decision.reason_code,
            state=CaseState.ASSESSED,
            input_value={"facts": facts, "guidance_source": guidance["source"]},
            output_value=decision_data,
        )
        self.store.save_ledger(
            case_id, self._ledger_for(facts, list(result.injections), decision_data)
        )

        data_update: dict[str, Any] = {
            "documents": [dict(doc) for doc in result.docs],
            "injections": list(result.injections),
            "verification": verification.to_dict(),
            "guidance": guidance,
            "policy": decision_data,
            "policy_engine": self.policy.name,
            "extractor": result.extractor_name,
        }

        if decision.verdict is Verdict.NOT_SUPPORTED:
            self.store.transition(case_id, CaseState.REFUSED)
            self.store.update_case(
                case_id,
                verdict=decision.verdict.value,
                reason_code=decision.reason_code.value,
                reason=decision.reason,
                data=data_update,
            )
            self.store.audit.append(
                case_id=case_id,
                actor="agent",
                action="appeal_refused_without_browser_action",
                reason_code=decision.reason_code,
                state=CaseState.REFUSED,
                input_value={"policy": decision_data},
                output_value={"reason": decision.reason},
                metadata={"browser_actions": 0, "submission_attempts": 0},
            )
            self.write_trace(case_id)
            return self._summary(case_id)

        if decision.verdict is not Verdict.SUPPORTED:
            self.store.transition(case_id, CaseState.NEEDS_REVIEW)
            self.store.update_case(
                case_id,
                verdict=decision.verdict.value,
                reason_code=decision.reason_code.value,
                reason=decision.reason,
                data=data_update,
            )
            self.store.audit.append(
                case_id=case_id,
                actor="agent",
                action="insufficient_evidence_held_for_review",
                reason_code=decision.reason_code,
                state=CaseState.NEEDS_REVIEW,
                output_value={"reason": decision.reason},
                metadata={"browser_actions": 0},
            )
            self.write_trace(case_id)
            return self._summary(case_id)

        case = self.store.get_case(case_id)
        if not case["authorized"]:
            self.store.transition(case_id, CaseState.NEEDS_REVIEW)
            self.store.update_case(
                case_id,
                verdict=Verdict.INSUFFICIENT_EVIDENCE.value,
                reason_code=ReasonCode.NOT_AUTHORIZED.value,
                reason="Evidence supports an appeal, but the director has not authorized submission.",
                data=data_update,
            )
            self.store.audit.append(
                case_id=case_id,
                actor="agent",
                action="authorization_gate_stopped_submission",
                reason_code=ReasonCode.NOT_AUTHORIZED,
                state=CaseState.NEEDS_REVIEW,
            )
            self.write_trace(case_id)
            return self._summary(case_id)

        packet = self._build_packet(case, facts, decision_data)
        data_update["appeal_packet"] = packet
        self.store.transition(case_id, CaseState.AUTHORIZED)
        self.store.update_case(case_id, data=data_update)
        self.store.audit.append(
            case_id=case_id,
            actor="authorization-gate",
            action="single_appeal_authorized",
            reason_code=ReasonCode.SUBMISSION_RECEIVED,
            state=CaseState.AUTHORIZED,
            output_value={
                "idempotency_key": packet["idempotency_key"],
                "evidence_hash": packet["evidence_hash"],
            },
        )

        existing_appeal = self.store.get_portal_appeal_by_key(packet["idempotency_key"])
        self.store.audit.append(
            case_id=case_id,
            actor="one-shot-guard",
            action="pre_submit_existence_check",
            reason_code=ReasonCode.DUPLICATE_PREVENTED
            if existing_appeal
            else ReasonCode.PREFLIGHT_CLEAR,
            state=CaseState.AUTHORIZED,
            input_value={"idempotency_key": packet["idempotency_key"]},
            output_value={
                "found": existing_appeal is not None,
                "confirmation_ref": existing_appeal["confirmation_ref"]
                if existing_appeal
                else None,
            },
            metadata={"browser_actions": 0 if existing_appeal else 1},
        )
        if existing_appeal:
            self.store.transition(case_id, CaseState.SUBMITTING)
            self.store.transition(case_id, CaseState.SUBMITTED)
            self.store.update_case(
                case_id,
                verdict=Verdict.SUPPORTED.value,
                reason_code=ReasonCode.DUPLICATE_PREVENTED.value,
                reason="An appeal for this company and penalty reference already existed; no second submission was made.",
                data={"submission": {"duplicate": True, "confirmation_ref": existing_appeal["confirmation_ref"]}},
            )
            self.write_trace(case_id)
            return self._summary(case_id)

        self.store.transition(case_id, CaseState.SUBMITTING)
        self.store.audit.append(
            case_id=case_id,
            actor="browser",
            action="submit_official_style_form",
            reason_code=ReasonCode.SUBMISSION_RECEIVED,
            state=CaseState.SUBMITTING,
            input_value={"url": f"{self.config.portal_base_url}/portal/case/{case_id}"},
            output_value={"idempotency_key": packet["idempotency_key"]},
        )

        owns_browser = browser is None
        active_browser = browser
        try:
            if active_browser is None:
                active_browser = BrowserAdapter(
                    base_url=self.config.portal_base_url,
                    is_killed=self.store.is_killed,
                    screenshot_dir=self.config.screenshot_dir,
                    step_delay_ms=self.config.browser_step_delay_ms,
                    headless=self.config.headless,
                )
            scenario = case["data"]["scenario"]
            timeout_ms = (
                simulate_timeout_override
                if simulate_timeout_override is not None
                else (self.config.submit_timeout_ms if scenario["submit_mode"] == "timeout" else 0)
            )
            browser_result = active_browser.submit_appeal(
                packet,
                simulate_timeout_ms=timeout_ms,
                screenshot_prefix=f"{case_id}-submit",
            )
            self.store.audit.append(
                case_id=case_id,
                actor="browser",
                action="submit_action_returned",
                reason_code=ReasonCode.SUBMISSION_UNRESOLVED
                if browser_result["timed_out"]
                else ReasonCode.SUBMISSION_RECEIVED,
                state=CaseState.SUBMITTING,
                output_value=browser_result,
            )
            if browser_result["timed_out"]:
                reconciliation = self.reconcile(case_id, active_browser)
                if reconciliation["found"]:
                    self.store.transition(case_id, CaseState.SUBMITTED)
                    self.store.update_case(
                        case_id,
                        verdict=Verdict.SUPPORTED.value,
                        reason_code=ReasonCode.SUBMISSION_RECEIVED.value,
                        reason=(
                            f"Submission timed out in the browser; One-Shot Guard established that "
                            f"the appeal was received ({reconciliation['confirmation_ref']}) and did not retry."
                        ),
                        data={"submission": {**browser_result, "reconciliation": reconciliation}},
                    )
                else:
                    self.store.transition(case_id, CaseState.UNRESOLVED)
                    self.store.update_case(
                        case_id,
                        verdict=Verdict.INSUFFICIENT_EVIDENCE.value,
                        reason_code=ReasonCode.SUBMISSION_UNRESOLVED.value,
                        reason="Submission outcome could not be established; no retry was attempted.",
                        data={"submission": {**browser_result, "reconciliation": reconciliation}},
                    )
                    self.store.audit.append(
                        case_id=case_id,
                        actor="one-shot-guard",
                        action="unresolved_submission_escalated",
                        reason_code=ReasonCode.SUBMISSION_UNRESOLVED,
                        state=CaseState.UNRESOLVED,
                        metadata={"retried": False},
                    )
            else:
                self.store.transition(case_id, CaseState.SUBMITTED)
                self.store.update_case(
                    case_id,
                    verdict=Verdict.SUPPORTED.value,
                    reason_code=(
                        ReasonCode.DUPLICATE_PREVENTED
                        if browser_result["duplicate"]
                        else ReasonCode.SUBMISSION_RECEIVED
                    ).value,
                    reason=decision.reason,
                    data={"submission": browser_result},
                )
                self.store.audit.append(
                    case_id=case_id,
                    actor="monitor",
                    action="submission_confirmed",
                    reason_code=ReasonCode.SUBMISSION_RECEIVED,
                    state=CaseState.SUBMITTED,
                    input_value=browser_result,
                    metadata={"monitor_status": "RECEIVED"},
                )
        finally:
            if owns_browser and active_browser is not None:
                active_browser.close()

        self.write_trace(case_id)
        return self._summary(case_id)

    def _summary(self, case_id: str) -> dict[str, Any]:
        case = self.store.get_case(case_id)
        return {
            "case_id": case_id,
            "scenario_id": case["scenario_id"],
            "state": case["state"],
            "verdict": case["verdict"],
            "reason_code": case["reason_code"],
            "reason": case["reason"],
            "company_number": case["company_number"],
            "penalty_reference": case["penalty_reference"],
            "confirmation_ref": (
                case["data"].get("submission", {}).get("confirmation_ref")
                or case["data"]
                .get("submission", {})
                .get("reconciliation", {})
                .get("confirmation_ref")
            ),
            "audit_events": len(self.store.get_events(case_id)),
        }

    def write_trace(self, case_id: str) -> Path:
        export = self.store.export_case(case_id)
        case = export["case"]
        folder = self.config.trace_dir / "cases"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{case_id}.json"
        path.write_text(
            json.dumps(export, indent=2, sort_keys=True, ensure_ascii=False), encoding="utf-8"
        )
        claims_path = self.config.evidence_dir / "claims.json"
        existing: list[dict[str, Any]] = []
        if claims_path.exists():
            existing = json.loads(claims_path.read_text(encoding="utf-8"))
        by_id = {item["case_id"]: item for item in existing}
        by_id[case_id] = {
            "case_id": case_id,
            "company_number": case["company_number"],
            "penalty_reference": case["penalty_reference"],
            "verdict": case["verdict"],
            "reason": case["reason"],
            "claims": export["ledger"],
            "audit_head": export["audit"][-1]["hash"] if export["audit"] else None,
        }
        claims_path.write_text(
            json.dumps([by_id[key] for key in sorted(by_id)], indent=2, sort_keys=True),
            encoding="utf-8",
        )
        return path
