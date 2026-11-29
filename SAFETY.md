# SAFETY.md

WAIVE is designed around a scarce, irreversible action: one initial appeal per penalty notice. Safety is therefore not a banner in the UI; it is the mechanism.

## 1. Guardrails

- **Deterministic eligibility**: Python rules decide `SUPPORTED`, `NOT_SUPPORTED` or `INSUFFICIENT_EVIDENCE`. No model judgment enters the verdict.
- **Verbatim grounding**: every fact quotes a substring of its source. `PinnedFieldExtractor` raises `GroundingError` on a tampered quote.
- **Trust partitioning**: inbox/web/voice content is untrusted. Injection markers are logged; no fact is created from that source.
- **Allow-list**: Playwright navigates only to the configured local portal origin. A non-allowlisted destination raises `UnsafeDestination`.
- **Non-goal exclusion**: no email sending, payments, judge credentials, real filings or arbitrary external fetches.
- **Explicit refusal**: hardship, dormancy, forgotten deadlines and accountant reliance produce `NO_ELIGIBLE_GROUND`.

Proof: `python -m waive attacks` → 8/8 PASS.

## 2. Live monitoring

The workspace shows each state transition, the evidence ledger, the FileClerk verification record, the submission record and the audit trail as they happen. The portal keeps its own event list per confirmation reference.

Audit events include actor, action, reason code, state, input hash, output hash, timestamp and metadata. The chain is recomputed by `python -m waive verify`.

## 3. Kill switch

`POST /api/kill {"enabled": true}` engages a global kill switch. `BrowserAdapter.check_kill()` runs before navigation, before form fill and before submit. A killed case transitions to `KILLED`, which is terminal. The UI button performs the same action.

Proof: `tests/test_safety.py::test_kill_switch_halts_run` and attack 7.

## 4. Audit trail

`audit_events` is append-only. Each event stores the previous event's hash and its own SHA-256 over canonical JSON. `python -m waive verify` recomputes the full chain and checks:

- no duplicate `(company_number, penalty_reference)` portal appeals;
- no submitted case without a ledger;
- no submitted case without a persisted portal appeal.

Generated case exports live under `traces/cases/`, the aggregated claim ledger at `evidence/claims.json`, and the frozen run summary at `traces/demo_trace.json`.

## One-Shot Guard details

Before submission, WAIVE queries persisted portal state for `sha256(company_number + penalty_reference)`. The portal enforces uniqueness at the database level. If the browser times out after clicking Submit, WAIVE opens the portal status page and reconciles from the source of truth. It never retries an uncertain submission; if state cannot be established, the case becomes `UNRESOLVED` for human review.

## What is deliberately not done

- No real Companies House form is contacted.
- No synthetic evidence is represented as a real case.
- No private document is uploaded anywhere.
- No instruction inside evidence is treated as an instruction to the agent.
- No secret or key is committed.

## Reporting a safety issue

Open an issue with the scenario id, case export path and expected invariant. Include the output of `python -m waive verify`; do not hand-edit trace files.
