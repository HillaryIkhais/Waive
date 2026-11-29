# Demonstrations

## Main film — `waive-demo.mp4`

A **2:58, 1920×1080, 24 fps** narrated proof film for the Agentware 2026 submission.
It opens with the situation and the problem — a director's £750 penalty letter, one
initial appeal, and why the instinctive excuse is not an eligible ground — before
introducing WAIVE and the worked example. It then moves through the source-linked
proof ledger, the deterministic decision and One-Shot Guard, one unbroken unattended
run, and the attack/verification sequence.

- `film/` — editable deterministic `seek(t)` production project: brief, style bible,
  storyboard, script, SRT captions, narration mix, real captured plates/clips, and
  the renderer. Rebuild instructions: `film/README.md`.
- `film/BRIEF.md` — judging strategy, reality/evidence register, creative direction.
- `film/STORYBOARD.md` — frame-purpose scene plan with timings.
- `film/STYLE.md` — palette, type, grid, motion and audio rules.
- `film/QA.md` — technical QA and claim-to-source report.
- `waive-cut-45s.mp4` — optional 45 s cut of the unattended run, the submission and
  the reconciliation.

## Earlier production — `motion/`

The original 52 s film and its pipeline remain in `motion/` for provenance. They are
superseded by `film/`; do not submit the 52 s cut.

## The authoritative proof is the live run

The film is a presentation layer, not evidence in itself. Run the real thing:

```bash
python -m waive demo
python -m waive verify
python -m waive attacks
pytest -q
```

Every number in the film is read from `film/source/manifest.json`, which is produced
by `film/capture.py` from those real runs. Nothing is prerecorded by hand.
