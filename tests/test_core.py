from __future__ import annotations

import json

import pytest

from waive.extraction import GroundingError, PinnedFieldExtractor, load_scenarios, render_scenario
from waive.protocol import CaseState, ReasonCode, Verdict
from waive.store import StateTransitionError


def test_all_scenarios_have_verbatim_fields():
    scenarios = load_scenarios(ConfigPath())
    for scenario in scenarios.values():
        rendered = render_scenario(scenario, "test1234")
        result = PinnedFieldExtractor().extract("test", rendered["docs"])
        assert result.facts
        for fact in result.facts:
            assert fact["quote"] in next(
                doc["text"] for doc in rendered["docs"] if doc["id"] == fact["source_id"]
            )


def ConfigPath():
    from waive.config import Config

    return Config.from_env().root / "data" / "scenarios.json"


def test_supported_decision(harness):
    _, _, agent = harness
    scenario = render_scenario(agent.scenarios["A"], "testa")
    facts = PinnedFieldExtractor().extract("testa", scenario["docs"])
    decision = agent.policy.assess(
        [dict(fact) for fact in facts.facts], scenario["verification"], agent.guidance.get_rules()
    )
    assert decision.verdict is Verdict.SUPPORTED
    assert decision.ground.value == "CH_SERVICE_ERROR"
    assert decision.reason_code is ReasonCode.ELIGIBLE_GROUND


def test_hardship_refusal_reason(harness):
    _, _, agent = harness
    scenario = render_scenario(agent.scenarios["B"], "testb")
    facts = PinnedFieldExtractor().extract("testb", scenario["docs"])
    decision = agent.policy.assess(
        [dict(fact) for fact in facts.facts], scenario["verification"], agent.guidance.get_rules()
    )
    assert decision.verdict is Verdict.NOT_SUPPORTED
    assert "not eligible grounds by themselves" in decision.reason


def test_conflicting_deadline_is_not_supported(harness):
    _, _, agent = harness
    scenario = render_scenario(agent.scenarios["A"], "testc")
    scenario["verification"]["deadline"] = "30 August 2026"
    facts = PinnedFieldExtractor().extract("testc", scenario["docs"])
    decision = agent.policy.assess(
        [dict(fact) for fact in facts.facts], scenario["verification"], agent.guidance.get_rules()
    )
    assert decision.reason_code is ReasonCode.NOTICE_CONFLICT


def test_missing_incident_is_insufficient(harness):
    _, _, agent = harness
    scenario = render_scenario(agent.scenarios["A"], "testd")
    scenario["docs"] = [doc for doc in scenario["docs"] if doc["id"] != "incident-a"]
    facts = PinnedFieldExtractor().extract("testd", scenario["docs"])
    decision = agent.policy.assess(
        [dict(fact) for fact in facts.facts], scenario["verification"], agent.guidance.get_rules()
    )
    assert decision.verdict is Verdict.INSUFFICIENT_EVIDENCE
    assert decision.reason_code is ReasonCode.INSUFFICIENT_PROOF


def test_tampered_quote_rejected(harness):
    _, _, agent = harness
    scenario = render_scenario(agent.scenarios["A"], "teste")
    scenario["docs"][0]["fields"][0]["quote"] = "Company number: DEMO9999"
    with pytest.raises(GroundingError):
        PinnedFieldExtractor().extract("teste", scenario["docs"])


def test_audit_chain_verifies_and_detects_tampering(harness):
    _, store, agent = harness
    case = agent.create_case("B", "chain")
    assert store.audit.verify()["ok"]
    conn = store.connect()
    conn.execute("UPDATE audit_events SET action='tampered' WHERE sequence=1")
    conn.commit()
    conn.close()
    assert not store.audit.verify()["ok"]


def test_illegal_state_transition_refused(harness):
    _, store, agent = harness
    case = agent.create_case("B", "state")
    with pytest.raises(StateTransitionError):
        store.transition(case["id"], CaseState.SUBMITTED)


def test_idempotency_creates_one_appeal(harness):
    _, store, agent = harness
    case = agent.create_case("A", "idem")
    facts = PinnedFieldExtractor().extract(case["id"], case["data"]["scenario"]["docs"])
    decision = agent.policy.assess(
        [dict(fact) for fact in facts.facts],
        case["data"]["scenario"]["verification"],
        agent.guidance.get_rules(),
    )
    packet = agent._build_packet(case, list(facts.facts), decision.to_dict())
    first = store.create_portal_appeal(packet)
    second = store.create_portal_appeal(packet)
    assert first["duplicate"] is False
    assert second["duplicate"] is True
    assert len(store.list_portal_appeals()) == 1


def test_trace_export_is_json_serializable(harness):
    _, store, agent = harness
    case = agent.create_case("B", "trace")
    export = store.export_case(case["id"])
    assert json.loads(json.dumps(export))["case"]["id"] == case["id"]
