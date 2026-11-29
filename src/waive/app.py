from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from .agent import WAIVEAgent
from .audit import utc_now
from .config import Config
from .portal import case_form, confirmation, status_page
from .store import Store

config = Config.from_env()
config.ensure_dirs()
store = Store(config.db_path)
agent = WAIVEAgent(config, store)

app = FastAPI(title="WAIVE", description="One penalty. One appeal. Make it count.", version="1.0.0")
app.mount("/static", StaticFiles(directory=config.root / "static"), name="static")


@app.exception_handler(KeyError)
async def missing_resource(request: Request, exc: KeyError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"error": "NOT_FOUND", "detail": str(exc)})


@app.exception_handler(RuntimeError)
async def runtime_failure(request: Request, exc: RuntimeError) -> JSONResponse:
    return JSONResponse(status_code=409, content={"error": "STATE_CONFLICT", "detail": str(exc)})


def read_static(name: str) -> str:
    return (config.root / "static" / name).read_text(encoding="utf-8")


@app.get("/", response_class=HTMLResponse)
async def workspace() -> str:
    return read_static("index.html")


@app.get("/judges", response_class=HTMLResponse)
async def judges() -> str:
    return read_static("judges.html")


@app.get("/api/meta")
async def meta() -> dict[str, Any]:
    return {
        "name": "WAIVE",
        "tagline": "One penalty. One appeal. Make it count.",
        "environment": "LOCAL SANDBOX - NOT REAL COMPANIES HOUSE",
        "fileclerk_mode": config.fileclerk_mode,
        "guidance_mode": config.guidance_mode,
        "disclaimer": json.loads((config.root / "data" / "scenarios.json").read_text())["disclaimer"],
        "scenarios": [
            {
                "id": scenario["id"],
                "slug": scenario["slug"],
                "title": scenario["title"],
                "subtitle": scenario["subtitle"],
            }
            for scenario in agent.scenarios.values()
        ],
        "server_time": utc_now(),
    }


@app.post("/api/cases")
async def create_case(payload: dict[str, Any]) -> dict[str, Any]:
    scenario_id = str(payload.get("scenario_id", "A"))
    return agent.create_case(scenario_id)


@app.get("/api/cases")
async def list_cases() -> list[dict[str, Any]]:
    return [
        {
            "id": case["id"],
            "scenario_id": case["scenario_id"],
            "state": case["state"],
            "verdict": case["verdict"],
            "reason_code": case["reason_code"],
            "reason": case["reason"],
            "company_number": case["company_number"],
            "penalty_reference": case["penalty_reference"],
            "authorized": case["authorized"],
            "created_at": case["created_at"],
        }
        for case in store.list_cases()
    ]


@app.get("/api/cases/{case_id}")
async def get_case(case_id: str) -> dict[str, Any]:
    return store.export_case(case_id)


@app.post("/api/cases/{case_id}/authorize")
async def authorize(case_id: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    actor = (payload or {}).get("actor", "director")
    return agent.authorize(case_id, str(actor))


@app.post("/api/cases/{case_id}/run")
async def run_case(case_id: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    override = (payload or {}).get("simulate_timeout_ms")
    return await run_in_threadpool(
        agent.run, case_id, simulate_timeout_override=int(override) if override is not None else None
    )


@app.get("/api/kill")
async def kill_status() -> dict[str, Any]:
    return {"enabled": store.is_killed()}


@app.post("/api/kill")
async def set_kill(payload: dict[str, Any]) -> dict[str, Any]:
    enabled = bool(payload.get("enabled", True))
    return {"enabled": agent.set_kill(enabled)}


@app.get("/api/verify")
async def verify() -> dict[str, Any]:
    audit = store.audit.verify()
    invariants = store.verify_invariants()
    return {
        "ok": bool(audit["ok"] and invariants["ok"]),
        "audit": audit,
        "invariants": invariants,
        "portal_appeals": len(store.list_portal_appeals()),
    }


@app.get("/api/portal/appeals")
async def portal_appeals(key: str | None = None) -> dict[str, Any]:
    if key:
        appeal = store.get_portal_appeal_by_key(key)
        return {"found": appeal is not None, "appeal": appeal}
    return {"appeals": store.list_portal_appeals()}


@app.get("/portal/case/{case_id}", response_class=HTMLResponse)
async def portal_case(case_id: str) -> str:
    case = store.get_case(case_id)
    return case_form(case, case["data"])


@app.post("/portal/appeals", response_class=HTMLResponse)
async def portal_submit(request: Request) -> str:
    raw = await request.body()
    parsed = parse_qs(raw.decode("utf-8"), keep_blank_values=True)
    values = {key: items[0] for key, items in parsed.items() if items}
    delay_ms = min(max(int(values.get("simulate_timeout_ms", "0")), 0), 8000)
    result = store.create_portal_appeal(values)
    if delay_ms:
        await run_in_threadpool(time.sleep, delay_ms / 1000)
    return confirmation(result["appeal"], result["duplicate"])


@app.get("/portal/status/{reference}", response_class=HTMLResponse)
async def portal_status(reference: str) -> str:
    appeal = store.get_portal_appeal_by_ref(reference)
    if appeal is None:
        return HTMLResponse("<h1>Not found</h1>", status_code=404)
    return status_page(appeal, store.portal_appeal_events(appeal["id"]))


@app.get("/portal/appeals", response_class=HTMLResponse)
async def portal_list() -> str:
    rows = "".join(
        f"<li>{item['confirmation_ref']} · {item['company_number']} · {item['penalty_reference']} · {item['status']}</li>"
        for item in store.list_portal_appeals()
    )
    return f"<h1>Sandbox appeal register</h1><ul>{rows}</ul>"
