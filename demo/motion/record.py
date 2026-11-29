#!/usr/bin/env python3
"""Record one unbroken WAIVE UI run for the motion film.

No prerecorded output: the browser clicks the workspace's autonomous demo
button and waits for the server-produced verification toast.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "src"))

from playwright.sync_api import sync_playwright  # noqa: E402

from waive.demo import ensure_server  # noqa: E402

BASE = "http://127.0.0.1:8765"
RECORDING = HERE.parent / "recording"


def main() -> None:
    ensure_server(BASE)
    RECORDING.mkdir(parents=True, exist_ok=True)
    for stale in RECORDING.glob("*.webm"):
        stale.unlink()
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(headless=True, channel="chrome")
        except Exception:
            browser = pw.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1440, "height": 900},
            record_video_dir=str(RECORDING),
            record_video_size={"width": 1440, "height": 900},
        )
        page = context.new_page()
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_selector("#auto-btn")
        page.click("#auto-btn")
        page.wait_for_function(
            "() => document.getElementById('toast').textContent.includes('Trace verified')",
            timeout=180000,
        )
        page.wait_for_timeout(1800)
        context.close()
        browser.close()
    videos = list(RECORDING.glob("*.webm"))
    if not videos:
        raise SystemExit("no recording produced")
    target = RECORDING / "browser-run.webm"
    videos[0].rename(target)
    print(f"recording: {target}")


if __name__ == "__main__":
    main()
