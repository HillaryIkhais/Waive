# WAIVE proof film — creative brief

## Event and constraint

Agentware 2026, Browser Agent track. The brief allows **3 minutes maximum** and requires **one full unattended run from trigger to result, with no human touching the keyboard in the middle**. Judges run the repo themselves: the film is a claim, the trace is the receipt.

Final cut: **2:58 (178 s), 1920×1080, 24 fps, H.264/AAC**.

## Judging strategy

| Criterion | Weight | What the judge needs to see | Scene |
|---|---:|---|---|
| Autonomy | 30% | Trigger → decide → submit → confirm with no human input | Scene 6: one unbroken 14.84 s run, mapped across a 16 s scene, HUD `UNBROKEN RUN · 1 CLICK · 0 KEYSTROKES` |
| Usefulness | 25% | A delegated job with a costly irreversible consequence | Scenes 1–3: a personal £750 letter, one initial appeal, and why a convincing letter can waste it |
| Reliability | 20% | Refusal, injection, timeout, conflicting data | Scenes 2, 8, 9 |
| Engineering | 15% | Source-linked facts, deterministic policy, scoped browser | Scene 4: spaced `SOURCE → QUOTE → SHA-256 → VERDICT` nodes |
| Demo | 10% | Believe before running | Every scene uses real app surfaces and real command output |
| Safety bonus | +4 | Guardrails, live monitoring, kill switch, audit trail | Scenes 5, 10, 11, plus the live workspace |

No scene exists without a demonstrative or narrative purpose. No animation exists that does not reveal a fact, a boundary, or a state change.

## Competitive reference (public sources, read-only)

- `looplasso` (Agentware 2026, DEV Community): 2:26 demo, live worker, named model-call count and cost, trap-pack results committed. Standard: show the live run and publish the evidence path.
- `bill-shock auditor` (Agentware 2026 build log): 2:55 cut; author caught a number mismatch between voiceover (162 audit entries) and an on-screen local run (154) and a near-black flash at a join. Lesson applied here: every number in film, script, README and trace is generated from one manifest; crossfades at all joins; automated black-frame scan.
- Hackathon Raptors judging rubric page: presentation never exceeds 15% in their past events. Persuasion comes from verifiable behaviour, not cinematic gloss.

Techniques borrowed, not copied: live-run proof, named refusal codes, explicit honesty limits, short runtime with dense evidence.

## Product proposition

WAIVE investigates a late-filing penalty, pins each fact to a verbatim source passage, applies a deterministic policy engine, and submits exactly one appeal through a real browser against a sandbox portal — or refuses when the evidence does not support an appeal.

**Hero moment:** the confirmaton reference appears after a browser submission that the agent could have duplicated but did not.

## Reality and evidence register

| Claim shown in film | Implementation | Evidence artifact | Treatment |
|---|---|---|---|
| £750 penalty, one appeal | Scenario data + pinned GOV.UK excerpt | `data/scenarios.json`, `docs/JUDGES.md` | Show |
| Facts are verbatim and hashed | `PinnedFieldExtractor` | `evidence/claims.json` | Show + animate chain |
| Deadline checked against an offline fixture | `FileClerkAdapter` in default offline mode | case export `verification` block | Show with `OFFLINE SANDBOX FIXTURE · NOT LIVE COMPANIES HOUSE` on screen; never imply a live check |
| Hardship refused, zero browser actions | `PolicyEngine`, refusal branch | Case B export + audit | Show |
| Injection blocked | Untrusted docs yield no facts | Case C `prompt_injection_blocked` event | Show |
| One submission, no duplicate | `company_number + penalty_reference` key; SQLite unique constraint | Case C audit + portal table | Show |
| Timeout reconciled | Guard reads persisted portal state | Case C `reconcile_submission_state` | Show |
| 8/8 Trap Pack checks | `python -m waive attacks` | `demo/film/source/evidence/attacks.txt` | Show real output |
| Audit chain verifies | `python -m waive verify` | `demo/film/source/evidence/verify-final.txt` | Show real output |
| Kill switch halts a run | Checked before browser action | `tests/test_safety.py`, Act 5 controlled case | Show |
| Companies House portal | FastAPI + SQLite sandbox | `/portal/case/{id}` | Show, label sandbox everywhere |
| Company, notice, confirmation | Generated per run | Scenario disclaimer | Show, label synthetic |

Nothing in the film presents a synthetic record as real. No paid API, no real filing, no external message.

## Direction

**Premium cinematic motion design with neo-brutalist proof slams.** Trust, precision and legal evidence call for restraint; the refusal, injection and kill-switch moments call for hard, decisive graphic interruption. Hybrid is coherent because both languages share one grid, one type system and one accent colour. See `STYLE.md`.

**Narrative order is fixed:** situation → problem → personal cost → *then* WAIVE → *then* the worked example. The first 30 s never name the product and never show a case as a success story. HUD reads `A DIRECTOR'S LETTER` until 30 s. Every overlay occupies its own time window; no two overlap, and all chain nodes are spaced on the x-axis.

## Audio

One narrator, no music under the most important sentences beyond a ducked bed. Locally synthesised Piper voice (`en_US-ryan-high`, public-domain LJ Speech lineage), Mixkit free-licence bed/SFX with attribution in `assets/SOURCES.md`. SRT captions for muted viewing. Loudness target −16 LUFS, true peak −1.5 dBFS.

## Deliverables

Main MP4, editable HTML/`seek(t)` project, brief, storyboard, style bible, script, SRT, audio stems manifest, captured source plates/clips, QA report, claims report, 45 s short cut, rebuild instructions.
