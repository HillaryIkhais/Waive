# Storyboard — 2:58, twelve scenes in four movements

`F` = real app footage or real command output. `M` = designed motion over that footage. Nothing on screen is invented product output.

The opening deliberately earns attention before naming the product: **situation → problem → why it matters → only then WAIVE → only then the example**.

## Movement 1 — Why a judge should care

| # | Time | Purpose | F | M / camera | Narration beat | Proof on screen |
|---|---|---|---|---|---|---|
| 1 | 00:00–00:14 | **The situation, made personal** | Workspace intake plate | HUD reads `A DIRECTOR'S LETTER`; giant `£750`, `ONE APPEAL`, `One initial appeal.`; slow push 1.08→1.04 | "It's an ordinary Tuesday. A letter arrives. Your company filed late. The penalty is £750." | Scenario amount from `source/manifest.json` |
| 2 | 00:14–00:30 | **The problem** | Case B director statement | `WHAT EVERYONE SAYS` → `DORMANT COMPANY / ACCOUNTANT FORGOT / HARDSHIP` → red `NO_ELIGIBLE_GROUND` slam; `0 BROWSER ACTIONS` | "You get one initial appeal. One. The instinct is to explain. None of those is an eligible ground by itself." | Verbatim statement; Case B reason code |
| 3 | 00:30–00:44 | **Why it matters, then the project** | Case A ledger | `WHERE WAIVE COMES IN` → `NOT A LETTER WRITER. An evidence and decision agent.` | "A persuasive letter can spend the only real chance you have. That is the problem WAIVE exists to solve." | HUD switches to WAIVE at 30 s; no example before this point |

## Movement 2 — What the product actually does

| # | Time | Purpose | F | M / camera | Narration beat | Proof on screen |
|---|---|---|---|---|---|---|
| 4 | 00:44–00:58 | Pin and verify | Case A ledger, scrolled to a verbatim quote | Four separate nodes `SOURCE → VERBATIM QUOTE → SHA-256 → VERDICT`, spaced 432 px apart; then FileClerk callout with `OFFLINE SANDBOX FIXTURE · NOT LIVE COMPANIES HOUSE` | "Every fact is pinned to the exact sentence it came from; the deadline is checked against a clearly labelled offline fixture." | Claim quote; audit `evidence_pinned_and_grounded`; verification block |
| 5 | 00:58–01:12 | Decide and guard | Case A decision plate | Split `SUPPORTED` vs `NOT_SUPPORTED`, then One-Shot Guard key | "A deterministic policy decides. If the evidence is not there, it refuses with zero browser actions." | Policy reason codes; canonical idempotency key |

## Movement 3 — The unattended proof

| # | Time | Purpose | F | M / camera | Narration beat | Proof on screen |
|---|---|---|---|---|---|---|
| 6 | 01:12–01:28 | **Unattended run** | Unbroken 14.84 s Playwright recording: trigger click → three cases → verify toast, mapped across a 16 s scene at exact 16:9 so the toast is visible | HUD `UNBROKEN RUN · 1 CLICK · 0 KEYSTROKES`; slow push 1.02→1.06; no cuts inside the take | "One click. No keyboard after that. It investigates, decides, authorizes and verifies." | Live pipeline states; verification toast `Trace verified: 351 events, 26 portal records.` |
| 7 | 01:28–01:42 | Money moment | Real `BrowserAdapter` form fill and submit | `SUBMISSION_RECEIVED` + portal-written reference; labelled `SEPARATE CLOSE-UP CAPTURE` | "The agent's own browser fills the form and clicks submit. The portal writes the confirmation reference." | `CH-SBX-…` reference from that run |
| 8 | 01:42–01:56 | Timeout reconciliation | Real `BrowserAdapter` timeout capture | `CLICK ONCE → SUBMIT TIMEOUT → READ PORTAL STATE → RECONCILED · NO RETRY`; labelled `CONTROLLED TIMEOUT` | "No second click. WAIVE reads portal state and records one entry." | One confirmation reference, 0 duplicates |
| 9 | 01:56–02:08 | Attack lab | Case C injection ledger; real `waive attacks` output | Six cards stagger in; `ATTACKS 8/8 PASS` counter | "Injection, tampered quote, hostile destination, kill switch. Eight of eight checks pass." | `INJECTION_BLOCKED`, `DUPLICATE_PREVENTED`, `UNVERIFIED_CLAIM`, `KILLED`, `8/8 PASS` |

## Movement 4 — Control, verification, close

| # | Time | Purpose | F | M / camera | Narration beat | Proof on screen |
|---|---|---|---|---|---|---|
| 10 | 02:08–02:16 | Controlled kill | Killed case workspace | Red `KILLED · 0 BROWSER ACTIONS` stamp; `CONTROLLED TEST` | "Kill switch stops the run." | Audit halt before browser action |
| 11 | 02:16–02:32 | Audit verification | Real `waive verify` output | Green `TRACE VERIFIED OK`; 377-event hash head | "The audit chain verifies from disk. Nothing synthetic is presented as a real filing." | Real command stdout; `0 duplicates` |
| 12 | 02:32–02:58 | Close | Confirmation plate, dimmed | End card: `ONE PENALTY. ONE APPEAL. MAKE IT COUNT.`; repo line; honest sandbox line | "One penalty. One appeal. Make it count." | Repo URL; `LOCAL SANDBOX · NO REAL FILING` |

## Shot notes

- **Scene 6 is the submission's core claim.** The recording starts with the human click on `Run all three demonstration cases` and ends at the server-produced verification toast. No keyboard or mouse input occurs in between. The film contains no cut inside that take.
- **Scenes 7 and 8 are separate, labelled captures** of the same `BrowserAdapter.submit_appeal` code path with video recording enabled, so the actual form fields and confirmation are visible. They are not presented as part of the unbroken run.
- **Scene 9 attack output** is the stdout of `python -m waive attacks`, copied verbatim into the composition. The red stamps use the exact `code` strings from that output.
- **Scene 10 kill test** is a controlled case run with the switch engaged; it is labelled `CONTROLLED TEST` on screen so it cannot be confused with the unattended run.
- **No two overlays occupy the same time window.** Each scene's overlay fades out before the next fades in; the chain nodes are spaced on the x-axis rather than stacked. Persistent elements (HUD, caption, progress bar) live in separate vertical bands.
- Every join uses a 0.4 s crossfade except the two intentional hard slams (refusal, kill).

## Runtime budget

178 s total, 24 fps, 4272 frames. Narration 12 lines, 0 ms slot overrun. Captions cover all speech. Final 45 s cut is a continuous 01:12–01:57 excerpt covering the unattended run, the submission close-up and the timeout reconciliation (scenes 6–8). All captured footage is played as real FFmpeg-extracted frames at 10 fps (`source/frames/`), because headless Chrome cannot reliably seek the Playwright WebM captures; the nearest actual frame is chosen by time for every `seek(t)`.
