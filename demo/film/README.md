# WAIVE proof film — production project

A deterministic, reproducible `seek(t)` composition. Every frame is a pure function
of time: the page reads `script.json` and `source/manifest.json`, then seeks real
Playwright-captured footage to the requested instant. There are no CSS transitions,
timers, or hidden state between frames.

## Files

| File | Role |
|---|---|
| `BRIEF.md` | Event constraints, judging strategy, evidence register, direction |
| `STORYBOARD.md` | Eight-scene shot plan with timings and proof per scene |
| `STYLE.md` | Palette, typography, grid, motion, caption and audio rules |
| `film.html` | The composition itself — HTML/CSS plus `window.seek(t)` |
| `script.json` | Narration + captions + timing (single source for all surfaces) |
| `audio/` | `captions.srt`, `fit.json`, `mix.m4a` (narration + licensed bed + SFX) |
| `capture.py` | Captures real plates, clips, and command stdout into `source/` |
| `audio.py` | Synthesises narration, captions and the final local mix |
| `render.py` | Renders frames, encodes MP4, cuts the short version, runs QA |
| `source/` | Authentic app screenshots, Playwright video, command output, manifest |
| `source/frames/` | Real FFmpeg-extracted JPEG frames (10 fps) used for deterministic `seek(t)` playback |
| `QA.md` / `QA.json` | Technical checks and honesty report |

## Rebuild from committed assets

The captured footage, audio mix and script are committed, so a renderer with local
Chrome and Playwright can rebuild the exact film without re-running the app:

```bash
.venv/bin/python demo/film/render.py full --fps 24
.venv/bin/python demo/film/render.py encode --fps 24
.venv/bin/python demo/film/render.py short
.venv/bin/python demo/film/render.py qa
```

This overwrites `demo/waive-demo.mp4` and writes `demo/waive-cut-45s.mp4`.

## Full rebuild from a clean app

```bash
.venv/bin/python demo/film/capture.py   # real runs, real screenshots, real stdout
WAIVE_PIPER_MODEL=/path/to/en_US-ryan-high.onnx \
WAIVE_PIPER_CONFIG=/path/to/en_US-ryan-high.onnx.json \
  .venv/bin/python demo/film/audio.py
ffmpeg -y -i demo/film/audio/mix.wav -c:a aac -b:a 192k demo/film/audio/mix.m4a
.venv/bin/python demo/film/render.py full --fps 24
.venv/bin/python demo/film/render.py encode --fps 24
```

`capture.py` writes `source/manifest.json` with the confirmation references, reason
codes, Trap Pack stdout and verification output from that run. `film.html` reads that
file at load time, so the film's numbers cannot drift from the repository's evidence.

## Proof of authenticity

- `source/clips/unattended-run.webm` — one Playwright recording. A single click on
  **Run all three demonstration cases** starts it; no input follows; it ends at the
  server-generated verification toast. The film does not cut inside that take.
- `source/clips/agent-submit.webm` and `source/clips/agent-timeout.webm` — the real
  `BrowserAdapter.submit_appeal` path recorded with Playwright video. Both are labelled
  on screen as separate close-up captures of the same code path.
- `source/evidence/attacks.txt` and `verify-final.txt` — verbatim stdout of
  `python -m waive attacks` and `python -m waive verify`.
- `source/plates/` — live app states at genuine case IDs, including the controlled
  kill-switch test labelled `CONTROLLED TEST`.

- `source/frames/` contains real frames extracted from those same captured clips at
  10 fps by FFmpeg. Headless Chrome does not seek the Playwright WebM files reliably,
  so the composition selects the nearest actual frame by time instead of seeking a
  `<video>` element. The frames are not re-enactments; nothing is generated or typed.

No output is typed into the film. No synthetic record is presented as a real case.
No paid API, cloud render, or external messaging is used.

## Audio

Narration is locally synthesised with Piper (`en_US-ryan-high`, public-domain LJ Speech
lineage). Music and SFX are Mixkit free-licence assets downloaded and committed under
`demo/motion/assets/`; attribution is in `demo/motion/assets/SOURCES.md`. Mix targets
−16 LUFS / −1.5 dBFS true peak. `audio/captions.srt` mirrors the script for muted viewing.
