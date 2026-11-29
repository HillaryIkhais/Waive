# Film fact sources

Every on-screen claim is backed by a generated trace artifact. No output is prerecorded.

| Film claim | Source |
| --- | --- |
| `£750 penalty` | `data/scenarios.json`, `amount_display` |
| `one initial appeal` | `docs/JUDGES.md`, pinned GOV.UK guidance excerpt |
| `Every fact source-linked` | `evidence/claims.json`, ledger entries with source and quote |
| `File Clerk verifies the deadline` | Case export `verification.source = fileclerk-offline-fixture://filing-history` |
| `Service error inside the window` | Case A policy reason and `CH-INC-2026-0929` evidence |
| `Hardship refused` | Case B `NOT_SUPPORTED · NO_ELIGIBLE_GROUND` |
| `Injection blocked` | Case C `prompt_injection_blocked` audit event, 0 facts from untrusted source |
| `One appeal · one idempotency key` | Case C `single_appeal_authorized` and `pre_submit_existence_check` events |
| `Timeout reconciled` | Case C `submit_action_returned` timed out, then `reconcile_submission_state` found confirmation |
| `No duplicate` | `portal_appeals` unique idempotency key; exactly one case C appeal |
| `Audit verified` | `python -m waive verify` → `TRACE VERIFIED OK` |
| `3 cases · 1 agent` | `traces/demo_trace.json` |
| `no real filing` | Synthetic scenario disclaimer and sandbox portal banner |

Film source: one unbroken 15.28 s Playwright viewport recording of the live workspace's autonomous run. The first 0.4 s is skipped as recorder startup; later source frames are held under the end card. All overlays are designed graphics driven by `script.json`.
