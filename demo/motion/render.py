#!/usr/bin/env python3
"""Deterministic seek(t) renderer for the WAIVE proof film.

No CSS transitions, no timers, no state between frames. The source is the
unbroken Playwright viewport recording; this only renders motion overlays.
"""
import argparse
import functools
import http.server
import os
import shutil
import socketserver
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FILM_SECONDS = 52.0
SOURCE = HERE.parent / "recording" / "browser-run.webm"


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(HERE.parent), **kwargs)

    def log_message(self, *_args):
        pass


def server():
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", 8768), Handler)
    return httpd


def wait_ready(page):
    page.wait_for_function("window.ready === true", timeout=60000)


def seek_and_shoot(page, t, path):
    page.evaluate("(t) => window.seek(t)", float(t))
    page.evaluate(
        "() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"
    )
    page.screenshot(path=str(path), animations="disabled")


def render_frames(mode, fps, times=None):
    out = HERE / "out" / mode
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    httpd = server()
    import threading
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()

    chrome = os.environ.get("WAIVE_CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    launch = {"headless": True}
    if Path(chrome).exists():
        launch["executable_path"] = chrome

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
            **launch,
        )
        page = browser.new_page(
            viewport={"width": 1280, "height": 720}, device_scale_factor=1
        )
        page.goto("http://127.0.0.1:8768/motion/waive.html", wait_until="load")
        wait_ready(page)

        if times is None:
            total = int(FILM_SECONDS * fps)
            times = [i / fps for i in range(total)]
        for i, t in enumerate(times):
            seek_and_shoot(page, t, out / f"{i:06d}.png")
            if i % 150 == 0:
                print(f"{mode}: {i}/{len(times)}", flush=True)
        browser.close()
    httpd.shutdown()
    print(f"frames: {len(times)} -> {out}")


def encode(fps):
    frames = HERE / "out" / "full"
    expected = int(FILM_SECONDS * fps)
    actual = len(list(frames.glob("*.png")))
    if actual != expected:
        raise SystemExit(f"frame count {actual}, expected {expected}")
    audio = HERE / "audio" / "mix.m4a"
    if not audio.exists():
        audio = HERE / "audio" / "mix.wav"
    if not audio.exists():
        raise SystemExit(f"missing {audio}")
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    target = ROOT / "demo" / "waive-demo.mp4"
    cmd = [
        ffmpeg, "-y", "-v", "error",
        "-framerate", str(fps), "-i", str(frames / "%06d.png"),
        "-i", str(audio),
        "-frames:v", str(expected),
        "-c:v", "libx264", "-preset", "slow", "-crf", "17",
        "-pix_fmt", "yuv420p",
        "-color_range", "tv", "-colorspace", "bt709", "-color_trc", "bt709",
        "-color_primaries", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart", str(target),
    ]
    subprocess.run(cmd, check=True)
    print(f"final: {target}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["probe", "draft", "full", "encode"])
    ap.add_argument("--fps", type=int, default=30)
    args = ap.parse_args()
    if args.mode == "encode":
        encode(args.fps)
        return
    if args.mode == "probe":
        times = [0.6, 2.2, 4.2, 7.0, 12.0, 19.0, 23.5, 30.0, 38.0, 49.7]
        render_frames("probe", 2, times)
        return
    render_frames(args.mode, args.fps)


if __name__ == "__main__":
    main()
