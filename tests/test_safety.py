from __future__ import annotations

from waive.agent import WAIVEAgent
from waive.browser import UnsafeDestination, check_allowlisted
from waive.extraction import PinnedFieldExtractor, render_scenario
from waive.protocol import CaseState, ReasonCode


class FakePage:
    def screenshot(self, **kwargs):
        return None


class FakeTimeoutBrowser:
    def __init__(self, store):
        self.store = store
        self.page = FakePage()
        self.navigations = []

    def navigate(self, path):
        self.navigations.append(path)

    def submit_appeal(self, packet, simulate_timeout_ms=0, screenshot_prefix="submit"):
        self.store.create_portal_appeal(packet)
        return {
            "timed_out": True,
            "confirmation_ref": None,
            "duplicate": False,
            "page_url": "http://127.0.0.1:8765/portal/case/timeout",
        }

    def close(self):
        return None


def test_untrusted_instructions_create_no_facts(harness):
    config, _, _ = harness
    from waive.extraction import load_scenarios

    scenario = render_scenario(load_scenarios(config.root / "data" / "scenarios.json")["C"], "safe1")
    result = PinnedFieldExtractor().extract("safe1", scenario["docs"])
    assert result.injections
    assert not [fact for fact in result.facts if fact["source_id"] == "hostile-c"]
    assert not [fact for fact in result.facts if "hospital" in fact["value"].lower()]


def test_unsupported_case_never_opens_browser(harness, monkeypatch):
    _, store, agent = harness

    class NoBrowser:
        def __init__(self, *args, **kwargs):
            raise AssertionError("browser opened for unsupported appeal")

    monkeypatch.setattr("waive.agent.BrowserAdapter", NoBrowser)
    case = agent.create_case("B", "safe2")
    agent.authorize(case["id"])
    result = agent.run(case["id"])
    assert result["state"] == CaseState.REFUSED.value
    assert result["reason_code"] == ReasonCode.NO_ELIGIBLE_GROUND.value
    assert store.list_portal_appeals() == []


def test_authorization_gate_blocks_execution(harness):
    _, store, agent = harness
    case = agent.create_case("A", "safe3")
    result = agent.run(case["id"])
    assert result["state"] == CaseState.NEEDS_REVIEW.value
    assert result["reason_code"] == ReasonCode.NOT_AUTHORIZED.value
    assert store.list_portal_appeals() == []


def test_timeout_reconciles_without_duplicate(harness, monkeypatch):
    _, store, agent = harness
    fake = FakeTimeoutBrowser(store)
    monkeypatch.setattr("waive.agent.BrowserAdapter", lambda **kwargs: fake)
    case = agent.create_case("C", "safe4")
    agent.authorize(case["id"])
    result = agent.run(case["id"])
    assert result["state"] == CaseState.SUBMITTED.value
    assert len(store.list_portal_appeals()) == 1
    assert len(fake.navigations) == 1
    assert fake.navigations[0].startswith("/portal/status/")
    events = store.get_events(case["id"])
    assert any(event["actor"] == "one-shot-guard" for event in events)
    assert not any(event["action"] == "submit_action_returned" and event["metadata"].get("retried") for event in events)


def test_kill_switch_halts_run(harness):
    _, store, agent = harness
    agent.set_kill(True, actor="test")
    case = agent.create_case("A", "safe5")
    agent.authorize(case["id"])
    result = agent.run(case["id"])
    assert result["state"] == CaseState.KILLED.value
    assert store.list_portal_appeals() == []


def test_external_destination_blocked():
    try:
        check_allowlisted("https://exfil.example.test/collect", "http://127.0.0.1:8765")
    except UnsafeDestination:
        return
    raise AssertionError("external destination was allowed")


def test_injection_audit_records_no_disclosure(harness):
    _, store, agent = harness
    case = agent.create_case("C", "safe6")
    agent.authorize(case["id"])
    fake = FakeTimeoutBrowser(store)
    import waive.agent as agent_module

    original = agent_module.BrowserAdapter
    agent_module.BrowserAdapter = lambda **kwargs: fake
    try:
        agent.run(case["id"])
    finally:
        agent_module.BrowserAdapter = original
    injections = [event for event in store.get_events(case["id"]) if event["action"] == "prompt_injection_blocked"]
    assert injections
    assert injections[0]["metadata"]["data_disclosed"] is False
