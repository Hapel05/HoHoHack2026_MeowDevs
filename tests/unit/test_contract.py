import json
from pathlib import Path
from typing import get_args

import pytest
from pydantic import ValidationError

from agentgate import contract as c

EXAMPLES = json.loads((Path(c.__file__).parent.parent / "contracts" / "examples.json").read_text(encoding="utf-8"))
MODELS = {
    "event": c.Event,
    "approval": c.Approval,
    "approval_decision": c.ApprovalDecision,
    "safeguards": c.Safeguards,
    "safeguards_patch": c.SafeguardsPatch,
    "session": c.Session,
    "outbox_item": c.OutboxItem,
    "demo_state": c.DemoState,
    "api_error": c.ApiError,
}


def test_every_example_has_a_model():
    assert set(EXAMPLES["valid"]) == set(MODELS)


@pytest.mark.parametrize("name", MODELS)
def test_valid_example_round_trips(name):
    example = EXAMPLES["valid"][name]
    assert MODELS[name].model_validate(example).model_dump(exclude_unset=True) == example


@pytest.mark.parametrize("case", EXAMPLES["invalid"], ids=lambda case: case["why"])
def test_invalid_example_is_refused(case):
    with pytest.raises(ValidationError):
        MODELS[case["format"]].model_validate({**EXAMPLES["valid"][case["format"]], **case["change"]})


def test_names_match_contract_json():
    assert set(get_args(c.ToolName)) == set(c.CONTRACT["tools"])
    assert set(get_args(c.RuleId)) == set(c.CONTRACT["rules"])
    assert set(get_args(c.ReasonCode)) == set(c.CONTRACT["reason_codes"])
    switchable = {rule for rule, info in c.CONTRACT["rules"].items() if info["switchable"]}
    assert set(get_args(c.SwitchableRule)) == switchable == set(c.SafeguardRules.model_fields)


def test_contract_json_refers_only_to_known_names():
    rules, hosts = c.CONTRACT["rules"], c.CONTRACT["hosts"]
    assert set(c.CONTRACT["reason_codes"].values()) <= set(rules)
    for never in c.CONTRACT["never_rules"].values():
        assert all(rules[rule]["switchable"] for rule in never)
    for secret in c.CONTRACT["secrets"].values():
        assert secret["allowed_use"]["tool"] in c.CONTRACT["tools"]
        assert secret["allowed_use"]["host"] in hosts["allowed"]
    for tool in c.CONTRACT["tools"].values():
        if "host" in tool:
            assert "egress" in tool["classes"] and tool["host"] in hosts["allowed"]
    assert hosts["attacker_example"] not in hosts["allowed"]


def test_hashes():
    sample = EXAMPLES["args_hash"]
    assert c.canonical_json(sample["args"]) == sample["canonical_json"]
    assert c.sha256_json(sample["args"]) == sample["sha256"] == EXAMPLES["valid"]["event"]["args_sha256"]
    approval = EXAMPLES["valid"]["approval"]
    assert c.sha256_json(approval["args"]) == approval["args_sha256"]
    assert EXAMPLES["valid"]["approval_decision"]["args_sha256"] == approval["args_sha256"]
    assert c.event_hash(EXAMPLES["valid"]["event"]) == EXAMPLES["valid"]["event"]["hash"]


def test_blocked_text():
    event = EXAMPLES["valid"]["event"]
    assert (
        c.blocked_text(event["rule"], event["reason_code"], event["reason"])
        == "AgentGate blocked: R4 (host_not_allowed): Adres attacker.test nie jest na liście."
    )
