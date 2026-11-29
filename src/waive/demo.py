from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

import httpx

from .audit import utc_now
from .browser import BrowserAdapter
from .config import Config


def ensure_server(base_url: str) -> None:
    try:
        httpx.get(f"{base_url}/api/meta", timeout=1.5)
        return
    except httpx.HTTPError:
        pass
    import uvicorn

    thread = threading.Thread(
        target=uvicorn.run,
        args=(__import__("waive.app", fromlist=["app"]).app,),
        kwargs={"host": "127.0.0.1", "port": int(base_url.rsplit(":", 1)[1]), "log_level": "warning"},
        daemon=True,
    )
    thread.start()
    for _ in range(60):
        try:
            httpx.get(f"{base_url}/api/meta", timeout=1.0)
            return
        except httpx.HTTPError:
            time.sleep(0.25)
    raise RuntimeError("WAIVE server did not start")


def run_demo(*, capture_ui: bool = True) -> dict[str, Any]:
    config = Config.from_env()
    config.ensure_dirs()
    base_url = config.portal_base_url
    ensure_server(base_url)
    results: list[dict[str, Any]] = []
    browser = BrowserAdapter(
        base_url=base_url,
        is_killed=lambda: False,
        screenshot_dir=config.screenshot_dir,
        step_delay_ms=0,
        headless=config.headless,
    ) if capture_ui else None
    try:
        for scenario_id in ("A", "B", "C"):
            case = httpx.post(
                f"{base_url}/api/cases", json={"scenario_id": scenario_id}, timeout=10
            ).json()
            httpx.post(
                f"{base_url}/api/cases/{case['id']}/authorize",
                json={"actor": "director"},
                timeout=10,
            )
            outcome = httpx.post(
                f"{base_url}/api/cases/{case['id']}/run", json={}, timeout=120
            ).json()
            case_export = httpx.get(f"{base_url}/api/cases/{case['id']}", timeout=10).json()
            result = {
                "scenario_id": scenario_id,
                "case_id": case["id"],
                "penalty_reference": case["penalty_reference"],
                "state": outcome["state"],
                "verdict": outcome["verdict"],
                "reason_code": outcome["reason_code"],
                "reason": outcome["reason"],
                "confirmation_ref": outcome["confirmation_ref"],
                "audit_events": outcome["audit_events"],
                "facts": len(case_export["facts"]),
                "ledger_entries": len(case_export["ledger"]),
            }
            results.append(result)
            if browser is not None:
                browser.navigate(f"/?case={case['id']}")
                browser.page.screenshot(
                    path=str(config.screenshot_dir / f"demo-{scenario_id}-workspace.png"),
                    full_page=True,
                )
                browser.page.wait_for_timeout(250)
    finally:
        if browser is not None:
            browser.close()

    verification = httpx.get(f"{base_url}/api/verify", timeout=10).json()
    trace = {
        "generated_at": utc_now(),
        "environment": "LOCAL SANDBOX - NOT REAL COMPANIES HOUSE",
        "results": results,
        "verification": verification,
    }
    trace_path = config.trace_dir / "demo_trace.json"
    trace_path.write_text(json.dumps(trace, indent=2, sort_keys=True), encoding="utf-8")
    summary_lines = [
        "# WAIVE demonstration trace",
        "",
        "All records are synthetic sandbox records. No real Companies House service was contacted.",
        "",
        "| Case | Outcome | Reason | Confirmation | Audit events |",
        "| --- | --- | --- | --- | --- |",
    ]
    for result in results:
        summary_lines.append(
            f"| {result['scenario_id']} | {result['state']} | {result['reason_code']} · {result['reason']} | "
            f"{result['confirmation_ref'] or '—'} | {result['audit_events']} |"
        )
    summary_lines.extend(
        [
            "",
            f"Trace verification: {'PASS' if verification['ok'] else 'FAIL'}",
            f"Portal appeal records: {verification['portal_appeals']}",
            "",
        ]
    )
    (config.trace_dir / "demo_summary.md").write_text("\n".join(summary_lines), encoding="utf-8")
    return trace
