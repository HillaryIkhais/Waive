#!/usr/bin/env python3
"""Capture authentic WAIVE surfaces for the proof film.

Everything written here is produced by the running product:
  * plates  — Playwright screenshots of the live FastAPI app at real case states
  * clips   — Playwright video of an unattended UI run and of the real BrowserAdapter
              submitting through the sandbox portal (including a timeout reconciliation)
  * evidence — verbatim stdout of `python -m waive attacks` and `python -m waive verify`

No output is typed into the film. The film composes these artifacts only.
"""
from __future__ import annotations

import dataclasses
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SOURCE = HERE / "source"
PLATES = SOURCE / "plates"
CLIPS = SOURCE / "clips"
FRAMES = SOURCE / "frames"
EVIDENCE = SOURCE / "evidence"
BASE = "http://127.0.0.1:8765"
FRAME_FPS = 10
FRAME_KEYS = {
    "unattended-run": "run",
    "agent-submit": "submit",
    "agent-timeout": "timeout",
}
sys.path.insert(0, str(ROOT / "src"))

from playwright.sync_api import sync_playwright  # noqa: E402

from waive.agent import WAIVEAgent  # noqa: E402
from waive.browser import BrowserAdapter  # noqa: E402
from waive.config import Config  # noqa: E402
from waive.demo import ensure_server  # noqa: E402
from waive.store import Store  # noqa: E402


def extract_frames() -> dict:
    """Make seek(t) deterministic: frames, not HTML video seeking.

    Headless Chrome refuses to seek these Playwright WebM captures reliably, so the
    renderer selects an extracted real frame instead. The frames are derived from the
    captured clips by FFmpeg and are committed with the project.
    """
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    if FRAMES.exists():
        shutil.rmtree(FRAMES)
    FRAMES.mkdir(parents=True)
    info: dict[str, dict] = {}
    for label, key in FRAME_KEYS.items():
        dest = FRAMES / key
        dest.mkdir(parents=True)
        subprocess.run(
            [ffmpeg, "-y", "-v", "error", "-i", str(CLIPS / f"{label}.webm"),
             "-vf", f"fps={FRAME_FPS}", "-q:v", "3", str(dest / "%04d.jpg")],
            check=True,
        )
        count = len(list(dest.glob("*.jpg")))
        if count == 0:
            raise SystemExit(f"no frames extracted from {label}.webm")
        info[key] = {"fps": FRAME_FPS, "frames": count}
        print(f"frames: {key}.webm -> {count} JPEGs @ {FRAME_FPS} fps")
    (FRAMES / "manifest.json").write_text(
        json.dumps(info, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return info


def api(path: str, *, method: str = "GET", body: dict | None = None):
    response = httpx.request(method, f"{BASE}{path}", json=body, timeout=180)
    response.raise_for_status()
    return response.json()


def command(name: str, args: list[str]) -> str:
    python = ROOT / ".venv" / "bin" / "python"
    executable = str(python) if python.exists() else sys.executable
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    completed = subprocess.run(
        [executable, "-m", "waive", *args],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=True,
    )
    text = completed.stdout.strip() + "\n"
    (EVIDENCE / name).write_text(text, encoding="utf-8")
    print(f"evidence: {name} ({len(text.splitlines())} lines)")
    return text


def launch_browser(pw):
    try:
        return pw.chromium.launch(headless=True, channel="chrome")
    except Exception:
        return pw.chromium.launch(headless=True)


def shot(page, name: str, *, scene: str | None = None, scroll: str | None = None):
    if scene:
        page.goto(f"{BASE}/?case={scene}", wait_until="networkidle")
        page.wait_for_selector("#state-chip")
        page.wait_for_timeout(350)
    if scroll:
        page.evaluate(
            """(which) => {
                const node = document.getElementById(which);
                if (node) node.scrollTop = which === 'audit' ? 0 : node.scrollHeight;
            }""",
            scroll,
        )
        page.wait_for_timeout(220)
    target = PLATES / f"{name}.png"
    page.screenshot(path=str(target), animations="disabled")
    print(f"plate: {target.name}")


def main() -> None:
    for folder in (PLATES, CLIPS, EVIDENCE):
        folder.mkdir(parents=True, exist_ok=True)
    for stale in CLIPS.glob("*.webm"):
        stale.unlink()

    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    ensure_server(BASE)

    print("capturing real command output ...")
    attacks = command("attacks.txt", ["attacks"])
    verify = command("verify.txt", ["verify"])

    print("creating real cases ...")
    cases = {}
    exports = {}
    for scenario in ("A", "B", "C"):
        created = api("/api/cases", method="POST", body={"scenario_id": scenario})
        api(f"/api/cases/{created['id']}/authorize", method="POST", body={"actor": "director"})
        outcome = api(f"/api/cases/{created['id']}/run", method="POST", body={})
        export = api(f"/api/cases/{created['id']}")
        cases[scenario] = {
            "case_id": created["id"],
            "state": outcome["state"],
            "verdict": outcome["verdict"],
            "reason_code": outcome["reason_code"],
            "confirmation_ref": outcome.get("confirmation_ref"),
            "audit_events": outcome.get("audit_events"),
        }
        exports[scenario] = export
        print(f"case {scenario}: {outcome['state']} · {outcome['reason_code']}")

    with sync_playwright() as pw:
        browser = launch_browser(pw)
        context = browser.new_context(viewport={"width": 1920, "height": 1080})
        page = context.new_page()

        page.goto(BASE, wait_until="networkidle")
        page.wait_for_selector("#auto-btn")
        shot(page, "workspace-intake")
        shot(page, "case-a-decision", scene=cases["A"]["case_id"])
        shot(page, "case-a-ledger", scroll="ledger")
        shot(page, "case-b-refused", scene=cases["B"]["case_id"])
        shot(page, "case-c-injection", scene=cases["C"]["case_id"], scroll="ledger")
        shot(page, "case-c-audit", scroll="audit")

        ref_a = cases["A"]["confirmation_ref"]
        if ref_a:
            page.goto(f"{BASE}/portal/status/{ref_a}", wait_until="networkidle")
            shot(page, "confirmation-a")
        ref_c = cases["C"]["confirmation_ref"]
        if ref_c:
            page.goto(f"{BASE}/portal/status/{ref_c}", wait_until="networkidle")
            shot(page, "confirmation-c")
        page.goto(f"{BASE}/judges", wait_until="networkidle")
        shot(page, "judges")
        context.close()

        # One unbroken unattended UI run. Human input is exactly one click at the start.
        context = browser.new_context(
            viewport={"width": 1920, "height": 1080},
            record_video_dir=str(CLIPS),
            record_video_size={"width": 1920, "height": 1080},
        )
        page = context.new_page()
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_selector("#auto-btn")
        page.click("#auto-btn")
        page.wait_for_function(
            "() => document.getElementById('toast').textContent.includes('Trace verified')",
            timeout=180000,
        )
        page.wait_for_timeout(1200)
        context.close()
        browser.close()

    videos = sorted(CLIPS.glob("*.webm"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not videos:
        raise SystemExit("no unattended-run recording produced")
    videos[0].rename(CLIPS / "unattended-run.webm")
    print(f"clip: unattended-run.webm")

    # The real BrowserAdapter, with video enabled, performs the submission itself.
    base_config = Config.from_env()
    film_config = dataclasses.replace(
        base_config, screenshot_dir=SOURCE / "screenshots"
    )
    film_config.ensure_dirs()

    keep = {"unattended-run.webm"}
    for label, scenario, override in (
        ("agent-submit", "A", 0),
        ("agent-timeout", "C", 2500),
    ):
        for stale in CLIPS.glob("*.webm"):
            if stale.name not in keep:
                stale.unlink()
        store = Store(film_config.db_path)
        agent = WAIVEAgent(film_config, store)
        created = agent.create_case(scenario)
        agent.authorize(created["id"])
        adapter = BrowserAdapter(
            base_url=film_config.portal_base_url,
            is_killed=store.is_killed,
            screenshot_dir=film_config.screenshot_dir,
            step_delay_ms=250,
            headless=True,
            video_dir=CLIPS,
        )
        try:
            outcome = agent.run(
                created["id"], browser=adapter, simulate_timeout_override=override
            )
        finally:
            adapter.close()
        published = adapter.video_path
        if published is not None and published.exists():
            published.rename(CLIPS / f"{label}.webm")
            keep.add(f"{label}.webm")
        cases[f"film-{label}"] = {
            "case_id": created["id"],
            "state": outcome["state"],
            "reason_code": outcome.get("reason_code"),
            "confirmation_ref": outcome.get("confirmation_ref"),
        }
        print(f"clip: {label}.webm · {outcome['state']}")

    # Controlled kill-switch test, labelled as such in the film.
    api("/api/kill", method="POST", body={"enabled": True})
    killed = api("/api/cases", method="POST", body={"scenario_id": "A"})
    api(f"/api/cases/{killed['id']}/authorize", method="POST", body={"actor": "director"})
    killed_outcome = api(f"/api/cases/{killed['id']}/run", method="POST", body={})
    with sync_playwright() as pw:
        browser = launch_browser(pw)
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.goto(f"{BASE}/?case={killed['id']}", wait_until="networkidle")
        page.wait_for_selector("#state-chip")
        shot(page, "kill-controlled")
        browser.close()
    api("/api/kill", method="POST", body={"enabled": False})
    print(f"controlled kill test: {killed_outcome['state']}")

    print("extracting deterministic frames from the real clips ...")
    extract_frames()

    verify_after = command("verify-final.txt", ["verify"])
    manifest = {
        "captured_at": started,
        "environment": "LOCAL SANDBOX - NOT REAL COMPANIES HOUSE",
        "unattended_run": {
            "trigger": "one click on 'Run all three demonstration cases'",
            "human_input_after_trigger": "none",
            "video": "clips/unattended-run.webm",
        },
        "cases": cases,
        "case_a_ref": ref_a,
        "case_c_ref": ref_c,
        "attacks_output": attacks,
        "verify_output": verify,
        "verify_after_capture": verify_after,
        "policy_facts": {
            "penalty_display": exports["A"]["case"]["data"]["scenario"]["amount_display"],
            "penalty_reference": exports["A"]["case"]["penalty_reference"],
            "deadline": exports["A"]["case"]["data"]["scenario"]["deadline"],
            "idempotency_key": exports["A"]["case"]["data"]
                .get("appeal_packet", {}).get("idempotency_key"),
            "case_a_reason": cases["A"]["reason_code"],
            "case_b_reason": cases["B"]["reason_code"],
            "case_c_reason": cases["C"]["reason_code"],
        },
        "disclaimer": exports["A"]["case"]["data"]["source_disclaimer"],
    }
    (SOURCE / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    shutil.copy2(ROOT / "data" / "scenarios.json", SOURCE / "scenarios.json")
    print("manifest: source/manifest.json · scenarios: source/scenarios.json")


if __name__ == "__main__":
    main()
