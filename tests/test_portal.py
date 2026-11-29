from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from waive.app import app

client = TestClient(app)


def test_meta_reports_offline_sandbox():
    response = client.get("/api/meta")
    assert response.status_code == 200
    payload = response.json()
    assert payload["name"] == "WAIVE"
    assert "sandbox" in payload["environment"].lower()
    assert len(payload["scenarios"]) == 3


def test_case_create_and_export():
    created = client.post("/api/cases", json={"scenario_id": "B"}).json()
    exported = client.get(f"/api/cases/{created['id']}").json()
    assert exported["case"]["id"] == created["id"]
    assert exported["case"]["state"] == "INTAKE"
    assert exported["ledger"] == []


def test_portal_form_persists_and_refuses_duplicate():
    key = f"test-key-{uuid.uuid4().hex}"
    payload = {
        "case_id": "test-case",
        "company_number": "DEMOTEST",
        "penalty_reference": f"PEN-{key}",
        "company_name": "TEST LTD",
        "deadline": "30 September 2026",
        "ground": "CH_SERVICE_ERROR",
        "amount_pence": "75000",
        "evidence_hash": "abc",
        "idempotency_key": key,
        "narrative": "Sandbox form submission.",
        "simulate_timeout_ms": "0",
    }
    first = client.post("/portal/appeals", data=payload)
    second = client.post("/portal/appeals", data=payload)
    assert first.status_code == 200
    assert "Appeal received" in first.text
    assert "data-duplicate=\"false\"" in first.text
    assert "data-duplicate=\"true\"" in second.text
    lookup = client.get("/api/portal/appeals", params={"key": key}).json()
    assert lookup["found"] is True
    assert lookup["appeal"]["idempotency_key"] == key


def test_judge_page_available():
    response = client.get("/judges")
    assert response.status_code == 200
    assert "Judge verification path" in response.text
