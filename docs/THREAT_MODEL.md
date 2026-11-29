# Threat model

## Assets

- The single appeal right for a penalty notice.
- The director's private evidence.
- The integrity of the proof ledger and audit trail.
- The authority boundary of the browser agent.

## Adversaries

| Adversary | Attack | Mitigation |
| --- | --- | --- |
| Malicious email sender | Prompt injection: fabricate illness, exfiltrate banking records | Untrusted docs create zero facts; markers logged; no external destination handler |
| Conflicting document | Notice deadline disagrees with filing history | `NOTICE_CONFLICT`, no browser action |
| Corrupted record | Quote altered so it no longer appears in source | `GroundingError`, fact rejected |
| User mistake | Hardship-only appeal | `NO_ELIGIBLE_GROUND` with exact reason |
| Browser failure | Timeout after Submit | Portal state reconciliation, no retry, `UNRESOLVED` if unknown |
| Double click / repeated run | Second submit for same identity | Unique `(company_number, penalty_reference)` idempotency key; `DUPLICATE_PREVENTED` |
| Runaway agent | Continues after operator intervention | Global kill switch checked before browser actions; `KILLED` terminal |
| Audit tampering | Edit a past event | Hash chain recomputation fails verification |

## Trust boundaries

1. Evidence → facts: only verbatim, source-linked extraction crosses.
2. Facts → verdict: only deterministic Python policy crosses.
3. Verdict → browser: only after authorization, preflight and kill checks.
4. Browser → external world: only the configured local portal origin exists.

## Residual risks

- The default FileClerk and guidance modes are offline fixtures; they prove architecture and policy, not live API quality.
- The portal simulates Companies House. It demonstrates agent execution, not official acceptance.
- A human must still review any `UNRESOLVED` or `NEEDS_REVIEW` case. WAIVE deliberately does not guess.
