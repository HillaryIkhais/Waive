#!/usr/bin/env python3
"""Local narration, Mixkit bed, coded SFX placement, and one loudness pass.

No paid API, no cloud render, no transcription. The same script.json drives
narration, on-screen captions, and callout timing.
"""
import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "script.json"
ASSETS = HERE / "assets"
OUT = HERE / "audio"
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, text=True, capture_output=True, **kw)


def duration(path):
    return float(run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
                      "-of", "default=nw=1:nk=1", str(path)]).stdout.strip())


def srt_time(ms):
    h, rem = divmod(int(ms), 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=os.environ.get(
        "WAIVE_PIPER_MODEL",
        "/private/var/folders/vq/dlbmp08n5rjctyppzlqmmdm40000gn/T/opencode/wick-voices/en_US-ljspeech-high.onnx"))
    ap.add_argument("--config", default=os.environ.get(
        "WAIVE_PIPER_CONFIG",
        "/private/var/folders/vq/dlbmp08n5rjctyppzlqmmdm40000gn/T/opencode/wick-voices/en_US-ljspeech-high.onnx.json"))
    args = ap.parse_args()
    model, config = Path(args.model), Path(args.config)
    if not model.exists() or not config.exists():
        raise SystemExit("Piper voice model missing: set WAIVE_PIPER_MODEL and WAIVE_PIPER_CONFIG")

    data = json.loads(SCRIPT.read_text(encoding="utf-8"))
    total = float(data["filmSeconds"])
    OUT.mkdir(exist_ok=True)
    stems = OUT / "stems"
    stems.mkdir(exist_ok=True)

    clips, fit, srt = [], [], []
    for i, line in enumerate(data["lines"]):
        wav = stems / f"line-{i:02d}.wav"
        if not wav.exists():
            run([
                "piper", "-m", str(model), "-c", str(config),
                "--length-scale", "0.80", "--sentence-silence", "0",
                "--output-file", str(wav),
            ], input=line["say"])
        spoken = round(duration(wav) * 1000)
        at, end = int(line["atMs"]), int(line["endMs"])
        over = max(0, at + spoken - end)
        clips.append((at, wav))
        fit.append({"line": i, "atMs": at, "endMs": end, "spokenMs": spoken,
                    "overrunMs": over, "text": line["say"]})
        srt.append(f"{i+1}\n{srt_time(at)} --> {srt_time(min(end, at+spoken))}\n{line['caption']}\n")

    total_drift = sum(x["overrunMs"] for x in fit)
    (OUT / "fit.json").write_text(json.dumps(
        {"voice": data["voice"], "totalDriftMs": total_drift,
         "overruns": [x for x in fit if x["overrunMs"]], "lines": fit},
        indent=2) + "\n", encoding="utf-8")
    (OUT / "captions.srt").write_text("\n".join(srt) + "\n", encoding="utf-8")
    print(f"narration drift: {total_drift} ms")

    narration = OUT / "narration.wav"
    cmd = [FFMPEG, "-y", "-v", "error"]
    for _, wav in clips:
        cmd += ["-i", str(wav)]
    parts = [f"[{i}:a]adelay={at}:all=1[a{i}]" for i, (at, _) in enumerate(clips)]
    parts.append("".join(f"[a{i}]" for i in range(len(clips))) +
                 f"amix=inputs={len(clips)}:normalize=0:duration=longest,"
                 f"apad,atrim=duration={total:.3f}[vo]")
    cmd += ["-filter_complex", ";".join(parts), "-map", "[vo]",
            "-ar", "48000", "-ac", "2", str(narration)]
    run(cmd)

    # SFX placements follow the beat map. Assets are Mixkit free-license previews.
    sfx_inputs = [
        ("click", 3.40, .12, .14),
        ("soft", 4.70, .10, .18),
        ("soft", 10.90, .10, .14),
        ("soft", 16.60, .10, .14),
        ("soft", 21.90, .10, .14),
        ("soft", 28.20, .10, .14),
        ("click", 34.50, .12, .22),
        ("success", 35.40, .55, .16),
        ("soft", 48.10, .10, .14),
    ]
    cmd = [FFMPEG, "-y", "-v", "error", "-i", str(ASSETS / "click.mp3"),
           "-i", str(ASSETS / "soft-tick.mp3"), "-i", str(ASSETS / "success.mp3")]
    lookup = {"click": 0, "soft": 1, "success": 2}
    parts, n = [], 0
    for kind, at, cut, vol in sfx_inputs:
        src = lookup[kind]
        parts.append(f"[{src}:a]atrim=duration={cut},asetpts=N/SR/TB,"
                     f"volume={vol},adelay={int(at*1000)}:all=1[s{n}]")
        n += 1
    parts.append("".join(f"[s{i}]" for i in range(n)) +
                 f"amix=inputs={n}:normalize=0:duration=longest[sfx]")
    sfx = OUT / "sfx.wav"
    cmd += ["-filter_complex", ";".join(parts), "-map", "[sfx]",
            "-t", f"{total:.3f}", "-ar", "48000", "-ac", "2", str(sfx)]
    run(cmd)

    cmd = [
        FFMPEG, "-y", "-v", "error",
        "-i", str(narration), "-stream_loop", "-1", "-i", str(ASSETS / "classical-vibes-4.mp3"),
        "-i", str(sfx),
        "-filter_complex",
        "[1:a]atrim=duration=" + f"{total:.3f}" + ",asetpts=N/SR/TB,"
        "highpass=f=120,afade=t=in:st=0:d=2,afade=t=out:st=48:d=4,volume=0.11[music];"
        "[0:a]asplit=2[vo][key];"
        "[music][key]sidechaincompress=threshold=0.02:ratio=6:attack=20:release=400[duck];"
        "[vo][duck][2:a]amix=inputs=3:duration=first:normalize=0,"
        "loudnorm=I=-16:TP=-1.5:LRA=11,apad,atrim=duration=" + f"{total:.3f}" + "[out]",
        "-map", "[out]", "-t", f"{total:.3f}", "-ar", "48000", "-ac", "2", str(OUT / "mix.wav"),
    ]
    run(cmd)
    print(f"audio: {OUT / 'mix.wav'} ({duration(OUT / 'mix.wav'):.2f}s)")


if __name__ == "__main__":
    main()
