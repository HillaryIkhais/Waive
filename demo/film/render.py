#!/usr/bin/env python3
"""Deterministic seek(t) renderer for the 2:58 WAIVE proof film.

Every frame is a pure function of time: film.html reads the live manifest and
script, and seeks real Playwright-captured footage to the requested instant.
No CSS transitions, timers, or state carry between frames.

Usage:
    .venv/bin/python demo/film/render.py probe
    .venv/bin/python demo/film/render.py full --fps 24
    .venv/bin/python demo/film/render.py encode --fps 24
    .venv/bin/python demo/film/render.py short
"""
from __future__ import annotations

import argparse
import http.server
import json
import shutil
import socketserver
import subprocess
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FILM_SECONDS = 178.0
PORT = 8769
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"
TARGET = ROOT / "demo" / "waive-demo.mp4"
SHORT = ROOT / "demo" / "waive-cut-45s.mp4"


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(HERE.parent), **kwargs)

    def log_message(self, *_args):
        pass


def start_server():
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def launch_options() -> dict:
    options = {"headless": True}
    chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    if chrome.exists():
        options["executable_path"] = str(chrome)
    return options


def render_frames(mode: str, fps: int, times: list[float] | None = None) -> None:
    out = HERE / "out" / mode
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    httpd = start_server()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                args=[
                    "--deterministic-mode",
                    "--run-all-compositor-stages-before-draw",
                    "--disable-threaded-animation",
                    "--disable-checker-imaging",
                    "--font-render-hinting=none",
                    "--force-color-profile=srgb",
                    "--autoplay-policy=no-user-gesture-required",
                ],
                **launch_options(),
            )
            page = browser.new_page(
                viewport={"width": 1920, "height": 1080}, device_scale_factor=1
            )
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{PORT}/film/film.html", wait_until="load")
            page.wait_for_function("window.ready === true", timeout=90000)

            if times is None:
                times = [i / fps for i in range(int(FILM_SECONDS * fps))]
            for i, t in enumerate(times):
                page.evaluate("(t) => window.seek(t)", float(t))
                page.evaluate(
                    "() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"
                )
                page.screenshot(path=str(out / f"{i:06d}.png"), animations="disabled")
                if i % 240 == 0:
                    print(f"{mode}: {i}/{len(times)} @ {t:.2f}s", flush=True)
            if errors:
                print(f"page errors: {errors[:5]}")
            browser.close()
    finally:
        httpd.shutdown()
    print(f"frames: {len(times)} -> {out}")


def encode(fps: int) -> None:
    frames = HERE / "out" / "full"
    expected = int(FILM_SECONDS * fps)
    actual = len(list(frames.glob("*.png")))
    if actual != expected:
        raise SystemExit(f"frame count {actual}, expected {expected}")
    audio = HERE / "audio" / "mix.m4a"
    if not audio.exists():
        raise SystemExit(f"missing {audio}")
    cmd = [
        FFMPEG, "-y", "-v", "error",
        "-framerate", str(fps), "-i", str(frames / "%06d.png"),
        "-i", str(audio),
        "-frames:v", str(expected),
        "-c:v", "libx264", "-preset", "slow", "-crf", "17",
        "-pix_fmt", "yuv420p",
        "-color_range", "tv", "-colorspace", "bt709",
        "-color_trc", "bt709", "-color_primaries", "bt709",
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart", str(TARGET),
    ]
    subprocess.run(cmd, check=True)
    print(f"final: {TARGET}")


def short_cut() -> None:
    """A 45 s cut: the unattended run, the submission, and the reconciliation."""
    if not TARGET.exists():
        raise SystemExit(f"missing {TARGET}")
    cmd = [
        FFMPEG, "-y", "-v", "error", "-ss", "72", "-i", str(TARGET),
        "-t", "45", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", str(SHORT),
    ]
    subprocess.run(cmd, check=True)
    print(f"short cut: {SHORT}")


def qa() -> None:
    """Reproducible technical checks on the final film."""
    probe = json.loads(subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries",
         "format=duration,size:stream=width,height,r_frame_rate,codec_name",
         "-of", "json", str(TARGET)],
        check=True, text=True, capture_output=True,
    ).stdout)
    report = {
        "duration_s": float(probe["format"]["duration"]),
        "bytes": int(probe["format"]["size"]),
        "video": [s for s in probe["streams"] if s.get("width")],
        "audio": [s for s in probe["streams"] if s.get("codec_name") == "aac"],
    }
    black = subprocess.run(
        [FFMPEG, "-v", "error", "-i", str(TARGET),
         "-vf", "blackdetect=d=0.5:pix_th=0.08", "-an", "-f", "null", "-"],
        text=True, capture_output=True,
    ).stderr
    report["black_segments_over_0.5s"] = [
        line for line in black.splitlines() if "black_start" in line
    ]
    loud = subprocess.run(
        [FFMPEG, "-v", "info", "-i", str(TARGET),
         "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
         "-f", "null", "-"],
        text=True, capture_output=True,
    ).stderr
    report["loudness"] = [
        line.strip() for line in loud.splitlines()
        if line.strip().startswith('"') and (
            "input_i" in line or "input_tp" in line or "input_lra" in line
        )
    ]
    fit = json.loads((HERE / "audio" / "fit.json").read_text(encoding="utf-8"))
    report["narration_drift_ms"] = fit["totalDriftMs"]
    report["narration_overruns"] = len(fit["overruns"])
    manifest = json.loads((HERE / "source" / "manifest.json").read_text(encoding="utf-8"))
    report["attacks_line"] = manifest["attacks_output"].strip().splitlines()[-1]
    report["verify_line"] = manifest["verify_after_capture"].strip().splitlines()[-1]
    out = HERE / "QA.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["probe", "draft", "full", "encode", "short", "qa"])
    ap.add_argument("--fps", type=int, default=24)
    args = ap.parse_args()
    if args.mode == "encode":
        encode(args.fps)
    elif args.mode == "short":
        short_cut()
    elif args.mode == "qa":
        qa()
    elif args.mode == "probe":
        render_frames("probe", 2, [
            3.0, 18.0, 33.0, 47.0, 54.0, 61.0, 69.0, 78.0,
            87.0, 87.7, 95.0, 108.0, 121.0, 131.0, 144.0, 158.0, 170.0,
        ])
    else:
        render_frames(args.mode, args.fps)


if __name__ == "__main__":
    main()
