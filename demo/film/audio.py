#!/usr/bin/env python3
"""Local narration, licensed bed, coded SFX and one loudness pass.

No paid API and no cloud render. `script.json` is the single source for
narration, captions and timing; film.html reads the same file.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SCRIPT = HERE / "script.json"
ASSETS = ROOT / "demo" / "motion" / "assets"
OUT = HERE / "audio"
STEMS = OUT / "stems"
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, text=True, capture_output=True, **kw)


def duration(path: Path) -> float:
    return float(
        run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", str(path)]).stdout.strip()
    )


def srt_time(ms: int) -> str:
    h, rem = divmod(int(ms), 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def speak(text: str, wav: Path, model: Path, config: Path, scale: float) -> None:
    run([
        "piper", "-m", str(model), "-c", str(config),
        "--length-scale", f"{scale:.2f}", "--sentence-silence", "0",
        "--output-file", str(wav),
    ], input=text)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=os.environ.get("WAIVE_PIPER_MODEL"))
    ap.add_argument("--config", default=os.environ.get("WAIVE_PIPER_CONFIG"))
    args = ap.parse_args()
    if not args.model or not args.config:
        raise SystemExit(
            "Piper voice required: set WAIVE_PIPER_MODEL and WAIVE_PIPER_CONFIG "
            "to a local en_US voice pair (e.g. en_US-ryan-high)."
        )
    model, config = Path(args.model), Path(args.config)
    if not model.exists() or not config.exists():
        raise SystemExit("Piper voice missing: set WAIVE_PIPER_MODEL and WAIVE_PIPER_CONFIG")

    data = json.loads(SCRIPT.read_text(encoding="utf-8"))
    total = float(data["filmSeconds"])
    OUT.mkdir(exist_ok=True)
    STEMS.mkdir(exist_ok=True)

    clips, fit, srt = [], [], []
    for i, line in enumerate(data["lines"]):
        wav = STEMS / f"line-{i:02d}.wav"
        at, end = int(line["atMs"]), int(line["endMs"])
        slot = end - at
        scale = 0.90
        for attempt in range(4):
            speak(line["say"], wav, model, config, scale)
            spoken = round(duration(wav) * 1000)
            if spoken <= slot:
                break
            scale -= 0.05
        over = max(0, at + spoken - end)
        clips.append((at, wav))
        fit.append({"line": i, "atMs": at, "endMs": end, "spokenMs": spoken,
                    "scale": round(scale, 2), "overrunMs": over, "text": line["say"]})
        srt.append(
            f"{i+1}\n{srt_time(at)} --> {srt_time(min(end, at + spoken))}\n{line['caption']}\n"
        )
        print(f"line {i:02d}: {spoken} ms / {slot} ms slot, scale {scale:.2f}")

    total_drift = sum(x["overrunMs"] for x in fit)
    (OUT / "fit.json").write_text(json.dumps(
        {"voice": data["voice"], "totalDriftMs": total_drift,
         "overruns": [x for x in fit if x["overrunMs"]], "lines": fit},
        indent=2) + "\n", encoding="utf-8")
    (OUT / "captions.srt").write_text("\n".join(srt) + "\n", encoding="utf-8")
    print(f"narration drift: {total_drift} ms")

    cmd = [FFMPEG, "-y", "-v", "error"]
    for _, wav in clips:
        cmd += ["-i", str(wav)]
    parts = [f"[{i}:a]adelay={at}:all=1[a{i}]" for i, (at, _) in enumerate(clips)]
    parts.append(
        "".join(f"[a{i}]" for i in range(len(clips))) +
        f"amix=inputs={len(clips)}:normalize=0:duration=longest,apad,atrim=duration={total:.3f}[vo]"
    )
    cmd += ["-filter_complex", ";".join(parts), "-map", "[vo]",
            "-ar", "48000", "-ac", "2", str(OUT / "narration.wav")]
    run(cmd)

    # One original low-frequency impact, synthesised locally.
    impact = OUT / "impact.wav"
    run([FFMPEG, "-y", "-v", "error", "-f", "lavfi",
         "-i", "aevalsrc=0.55*sin(2*PI*48*t)*exp(-9*t):d=0.9:s=48000",
         "-ac", "1", str(impact)])

    placements = [
        ("soft", 2.0, .12, .18), ("soft", 21.2, .10, .16),
        ("soft", 35.2, .10, .16), ("soft", 50.2, .10, .16),
        ("soft", 64.2, .10, .16), ("click", 93.8, .12, .24),
        ("success", 101.6, .55, .20), ("soft", 110.2, .10, .16),
        ("impact", 124.2, .70, .34), ("soft", 146.2, .10, .16),
        ("click", 162.0, .12, .18),
    ]
    cmd = [FFMPEG, "-y", "-v", "error",
           "-i", str(ASSETS / "click.mp3"),
           "-i", str(ASSETS / "soft-tick.mp3"),
           "-i", str(ASSETS / "success.mp3"),
           "-i", str(impact)]
    lookup = {"click": 0, "soft": 1, "success": 2, "impact": 3}
    parts, n = [], 0
    for kind, at, cut, vol in placements:
        src = lookup[kind]
        parts.append(
            f"[{src}:a]atrim=duration={cut},asetpts=N/SR/TB,volume={vol},"
            f"adelay={int(at*1000)}:all=1[s{n}]"
        )
        n += 1
    parts.append("".join(f"[s{i}]" for i in range(n)) +
                 f"amix=inputs={n}:normalize=0:duration=longest[sfx]")
    cmd += ["-filter_complex", ";".join(parts), "-map", "[sfx]",
            "-t", f"{total:.3f}", "-ar", "48000", "-ac", "2", str(OUT / "sfx.wav")]
    run(cmd)

    cmd = [
        FFMPEG, "-y", "-v", "error",
        "-i", str(OUT / "narration.wav"),
        "-stream_loop", "-1", "-i", str(ASSETS / "classical-vibes-4.mp3"),
        "-i", str(OUT / "sfx.wav"),
        "-filter_complex",
        f"[1:a]atrim=duration={total:.3f},asetpts=N/SR/TB,highpass=f=120,"
        f"afade=t=in:st=0:d=2,afade=t=out:st=173:d=5,volume=0.075[music];"
        f"[0:a]asplit=2[vo][key];"
        f"[music][key]sidechaincompress=threshold=0.02:ratio=7:attack=20:release=420[duck];"
        f"[vo][duck][2:a]amix=inputs=3:duration=first:normalize=0,"
        f"loudnorm=I=-16:TP=-1.5:LRA=11,apad,atrim=duration={total:.3f}[out]",
        "-map", "[out]", "-t", f"{total:.3f}", "-ar", "48000", "-ac", "2",
        str(OUT / "mix.wav"),
    ]
    run(cmd)
    run([FFMPEG, "-y", "-v", "error", "-i", str(OUT / "mix.wav"),
         "-c:a", "aac", "-b:a", "192k", str(OUT / "mix.m4a")])
    print(f"audio: {OUT / 'mix.m4a'} ({duration(OUT / 'mix.m4a'):.2f}s)")


if __name__ == "__main__":
    main()
