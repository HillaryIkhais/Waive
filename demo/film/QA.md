# QA — WAIVE proof film

Final artefact: `demo/waive-demo.mp4`. Machine-readable checks: `QA.json`.

## Technical

| Check | Result |
|---|---|
| Duration | **178.0 s** (2:58, inside the 3-minute cap) |
| Resolution / frame rate | **1920×1080, 24 fps**, H.264 |
| Size | **46,511,100 bytes** |
| Audio | AAC 48 kHz; **−17.37 LUFS integrated**, **−1.55 dBFS true peak**, LRA 13.50 |
| Black segments > 0.5 s | **none** |
| Narration drift | **0 ms** |
| Narration slot overruns | **0** |
| Trap Pack line in film | `ATTACKS 8/8 PASS` |
| Verify line in film | `TRACE VERIFIED OK` |

Loudness is close to the −16 LUFS / −1.5 dBFS target; the single-pass loudnorm stage
leaves integrated loudness slightly lower because long evidence holds are intentionally
quiet. True peak is within 0.05 dB of target. No clipping, dropout or black frame was
detected.

## Claim-to-source

| On-screen / narrated claim | Source |
|---|---|
| £750 penalty, one initial appeal | `source/manifest.json` → `policy_facts.penalty_display`; `source/scenarios.json` → case A `amount_display` |
| Dormant / accountant / hardship refused | case B verbatim statement; `NO_ELIGIBLE_GROUND` in `source/manifest.json`; `source/evidence/attacks.txt` |
| Facts verbatim and source-linked | `PinnedFieldExtractor`; audit event `evidence_pinned_and_grounded`; claim quote rendered from `source/scenarios.json` |
| Deadline check | `FileClerkAdapter` in default **offline fixture** mode; on screen labelled `OFFLINE SANDBOX FIXTURE · NOT LIVE COMPANIES HOUSE` |
| Canonical idempotency key | `source/manifest.json` → `policy_facts.idempotency_key`; `sha256(canonical company_number + penalty_reference)` from `src/waive/agent.py` |
| One unbroken run, 1 click, 0 keystrokes | `source/unattended_run` manifest entry; `capture.py` issues exactly one `page.click("#auto-btn")` then only waits; 14.84 s continuous WebM |
| Verification toast | Visible in the final run frames: `Trace verified: 351 events, 26 portal records.` |
| Portal-written confirmation | `CH-SBX-…` refs from `source/manifest.json`; rendered from the real confirmation plate and close-up clip |
| Timeout, no duplicate | `source/clips/agent-timeout.webm`; case C audit `reconcile_submission_state`; `duplicate_appeals: []` |
| 8/8 Trap Pack, `TRACE VERIFIED OK` | Verbatim stdout in `source/evidence/attacks.txt` and `verify-final.txt` |
| Kill switch halts before browser action | Controlled test plate labelled `CONTROLLED TEST`; `KILLED` in `source/evidence/attacks.txt` |

## Visual QA

- Overlay windows are **strictly serial**: each scene's overlay fades out before the next
  fades in. HUD, caption and progress bar occupy separate vertical bands.
- The four proof-chain nodes are spaced **432 px apart** (`left: 0/432/864/1296 px`);
  an earlier unitless `left` value had stacked them on top of one another — fixed.
- The `#window` is exact 16:9 (`1684×947`), so the captured 1920×1080 evidence is not
  cropped at the bottom. The verification toast is legible at 87.7 s.
- The caption is raised to `bottom: 210px` for the last seconds of the unattended run
  so it cannot cover that toast.
- Probe and final-MP4 OCR were checked at 3, 18, 33, 47, 61, 87.7, 121, 144 and 170 s.
  Story order confirmed: situation → problem → WAIVE → example → proof → close.

## Honesty limits

- Everything is a **local sandbox**. All companies, notices, incidents, portals and
  `CH-SBX-*` references are synthetic. No real Companies House filing occurs.
- File Clerk's default is an **offline fixture**, disclosed on screen; "verified" means
  checked against that fixture, not a live registry.
- The submission and timeout close-ups are **separate labelled captures** of the same
  `BrowserAdapter` code path. They are not part of the unbroken unattended take.
- The kill-switch shot is a **labelled controlled test**, not an interruption of the
  unattended run.
- Captured footage is played as **real FFmpeg-extracted frames at 10 fps** because
  headless Chrome cannot reliably seek the Playwright WebM files. No frame is generated
  or re-enacted; `source/frames/manifest.json` records the extraction.
- The film is a presentation layer. The authoritative proof is the live run:
  `python -m waive demo`, `python -m waive verify`, `python -m waive attacks`, `pytest -q`.

## Reproduce

```bash
.venv/bin/python demo/film/render.py full --fps 24
.venv/bin/python demo/film/render.py encode --fps 24
.venv/bin/python demo/film/render.py short
.venv/bin/python demo/film/render.py qa
```
