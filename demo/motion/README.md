# WAIVE proof film

`demo/waive-demo.mp4` is a 52 s film built from one unbroken 15.28 s Playwright viewport recording of WAIVE's real unattended workspace run. The recorder clicks **Run all three demonstration cases** and waits for the server-produced verification toast. No appeal output is prerecorded.

Portal frames are the agent's actual browser pages. Motion overlays, captions and end card are designed graphics driven by the same `script.json` as the narration.

## Rebuild from committed assets

```bash
.venv/bin/python demo/motion/render.py full --fps 24
.venv/bin/python demo/motion/render.py encode --fps 24
```

## Full rebuild

```bash
.venv/bin/python demo/motion/record.py
WAIVE_PIPER_MODEL=/path/to/en_US-ljspeech-high.onnx \
WAIVE_PIPER_CONFIG=/path/to/en_US-ljspeech-high.onnx.json \
  .venv/bin/python demo/motion/audio.py
ffmpeg -y -i demo/motion/audio/mix.wav -c:a aac -b:a 192k demo/motion/audio/mix.m4a
.venv/bin/python demo/motion/render.py full --fps 24
.venv/bin/python demo/motion/render.py encode --fps 24
```

`render.py` uses Chrome if available, otherwise bundled Chromium. `seek(t)` is a pure function of time; no CSS transitions or timers.

See `facts.md`, `BEATMAP.md` and `QA.md`.
