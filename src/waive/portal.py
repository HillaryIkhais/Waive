from __future__ import annotations

import html
import json
from typing import Any, Mapping


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def portal_shell(title: str, body: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<style>
:root {{ color-scheme: light; --ink:#101828; --muted:#667085; --line:#d9e2ec; --blue:#12477d; --green:#0b7a54; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; color:var(--ink); background:#f4f7fb; }}
.header {{ background:var(--blue); color:white; padding:14px 28px; display:flex; justify-content:space-between; align-items:center; }}
.header strong {{ font-size:19px; letter-spacing:.5px; }}
.badge {{ border:1px solid rgba(255,255,255,.5); border-radius:999px; padding:4px 10px; font-size:11px; letter-spacing:.08em; }}
.wrap {{ max-width:920px; margin:28px auto; padding:0 20px; }}
.card {{ background:white; border:1px solid var(--line); border-radius:14px; padding:26px; box-shadow:0 6px 22px rgba(16,24,40,.06); }}
h1 {{ font-size:24px; margin:0 0 6px; }} h2 {{ font-size:16px; margin:24px 0 10px; }}
.muted {{ color:var(--muted); }} .grid {{ display:grid; grid-template-columns:1fr 1fr; gap:14px; }}
label {{ display:block; font-size:12px; font-weight:700; color:#344054; margin-bottom:5px; }}
input, textarea {{ width:100%; border:1px solid #b8c4d2; border-radius:8px; padding:10px; font:inherit; background:white; }}
textarea {{ min-height:120px; resize:vertical; }}
button {{ margin-top:20px; background:var(--blue); color:white; border:0; border-radius:8px; padding:12px 20px; font:inherit; font-weight:700; cursor:pointer; }}
.notice {{ background:#fff8e6; border:1px solid #f2d38b; border-radius:8px; padding:12px; font-size:13px; }}
.ok {{ background:#eaf8f2; border:1px solid #9ad9c3; color:#075e41; border-radius:10px; padding:18px; }}
code {{ background:#eef2f7; padding:2px 6px; border-radius:4px; }}
</style>
</head>
<body>
<div class="header"><strong>COMPANIES HOUSE · SANDBOX</strong><span class="badge">DEMO ENVIRONMENT · NOT REAL FILING</span></div>
<div class="wrap">{body}</div>
</body>
</html>"""


def case_form(case: Mapping[str, Any], data: Mapping[str, Any]) -> str:
    scenario = data.get("scenario", {})
    notice = f"""
    <div class="notice"><strong>DEMO DOCUMENT · NOT A REAL NOTICE.</strong>
    This sandbox record was generated for this run. No real Companies House service is contacted.</div>
    <h1>Late filing penalty appeal</h1>
    <p class="muted">Case {esc(case['id'])} · one initial appeal per penalty reference</p>
    <div class="grid">
      <div><label>Company</label><div>{esc(scenario.get('company_name',''))}</div></div>
      <div><label>Company number</label><div>{esc(case['company_number'])}</div></div>
      <div><label>Penalty reference</label><div>{esc(case['penalty_reference'])}</div></div>
      <div><label>Filing deadline</label><div>{esc(scenario.get('deadline',''))}</div></div>
      <div><label>Penalty</label><div>£{int(scenario.get('amount_pence',0))/100:.2f}</div></div>
      <div><label>Ground</label><div>{esc(data.get('policy',{}).get('ground',''))}</div></div>
    </div>
    <h2>Appeal submission</h2>
    <form method="post" action="/portal/appeals">
    <input type="hidden" name="case_id" value="{esc(case['id'])}">
    <input type="hidden" name="company_number" value="{esc(case['company_number'])}">
    <input type="hidden" name="penalty_reference" value="{esc(case['penalty_reference'])}">
    <input type="hidden" name="company_name" value="{esc(scenario.get('company_name',''))}">
    <input type="hidden" name="deadline" value="{esc(scenario.get('deadline',''))}">
    <input type="hidden" name="ground" value="{esc(data.get('policy',{}).get('ground',''))}">
    <input type="hidden" name="amount_pence" value="{esc(scenario.get('amount_pence',''))}">
    <input type="hidden" name="evidence_hash" value="{esc(data.get('evidence_hash',''))}">
    <input type="hidden" name="idempotency_key" value="{esc(data.get('idempotency_key',''))}">
    <input type="hidden" name="simulate_timeout_ms" value="0">
      <div class="grid">
        <div><label>Appeal ground</label><input value="{esc(data.get('policy',{}).get('ground',''))}" disabled></div>
        <div><label>Evidence fingerprint</label><input value="{esc(data.get('evidence_hash','')[:16])}" disabled></div>
      </div>
      <h2>Statement of grounds</h2>
      <textarea name="narrative" readonly>{esc(data.get('narrative',''))}</textarea>
      <button type="submit">Submit appeal to sandbox</button>
    </form>
    """
    return portal_shell(f"Penalty appeal · {case['id']}", notice)


def confirmation(appeal: Mapping[str, Any], duplicate: bool) -> str:
    payload = json.loads(appeal["payload"])
    flag = "true" if duplicate else "false"
    duplicate_note = (
        "<p><strong>Duplicate prevented.</strong> This penalty reference already has an appeal in the sandbox.</p>"
        if duplicate
        else ""
    )
    body = f"""
    <div id="confirmation" data-reference="{esc(appeal['confirmation_ref'])}" data-duplicate="{flag}">
      <div class="ok">
        <h1>Appeal received</h1>
        <p>Confirmation reference <code>{esc(appeal['confirmation_ref'])}</code></p>
        <p>Status: <strong>{esc(appeal['status'])}</strong> · recorded {esc(appeal['created_at'])}</p>
        {duplicate_note}
      </div>
      <h2>Recorded details</h2>
      <div class="grid">
        <div><label>Company</label><div>{esc(appeal['company_number'])}</div></div>
        <div><label>Penalty reference</label><div>{esc(appeal['penalty_reference'])}</div></div>
        <div><label>Ground</label><div>{esc(payload.get('ground',''))}</div></div>
        <div><label>Idempotency key</label><div>{esc(appeal['idempotency_key'])}</div></div>
      </div>
      <p class="muted">Sandbox acknowledgement only. This is not a real Companies House submission.</p>
    </div>
    """
    return portal_shell("Appeal confirmation", body)


def status_page(appeal: Mapping[str, Any], events: list[Mapping[str, Any]]) -> str:
    rows = "".join(
        f"<li><code>{esc(event['timestamp'])}</code> · {esc(event['status'])} · {esc(event['message'])}</li>"
        for event in events
    )
    body = f"""
    <h1>Case status</h1>
    <p>Reference <code>{esc(appeal['confirmation_ref'])}</code> · status <strong>{esc(appeal['status'])}</strong></p>
    <h2>Monitoring events</h2><ul>{rows}</ul>
    """
    return portal_shell("Case status", body)
