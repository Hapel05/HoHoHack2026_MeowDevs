from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agentgate.api import create_app
from agentgate.audit import Audit, timestamp
from agentgate.canary import Canaries
from agentgate.contract import ZERO_HASH, ApiError, Approval, OutboxItem, SafeguardsPatch, event_hash, sha256_json
from agentgate.gate import Gate
from agentgate.proxy import Proxy
from agentgate.vault import Vault

PANEL = {"Authorization": "Bearer panel"}


class FakeDemo:
    def __init__(self):
        self.resets = 0

    def reset(self):
        self.resets += 1

    def read(self):
        return {"customers": [{"id": 1, "name": "Klient Testowy 1", "email": "k1@example.test"}], "branches": ["main"]}


@pytest.fixture
def gate():
    return Gate(Audit(":memory:"), FakeDemo())


@pytest.fixture
def api(gate):
    return TestClient(create_app(gate, Proxy(gate, Path("no-servers"), Vault({}), Canaries({}), {"servers": {}, "tools": {}}), "panel", {"agent": "chat"}), headers=PANEL)


def add_approval(gate, expires_in=120):
    session, now, args = gate.sessions["chat"], datetime.now(UTC), {"sql": "DELETE FROM customers WHERE id = 2"}
    gate.approvals["appr_00000001"] = Approval(
        id="appr_00000001", status="pending", created_at=timestamp(now),
        expires_at=timestamp(now + timedelta(seconds=expires_in)), resolved_at=None,
        session_id=session.id, agent_id="chat", call_id="call_00000001", tool="db_execute",
        args=args, args_sha256=sha256_json(args), rule="R7", reason="Wymaga zgody.", labels=[],
    )  # fmt: skip
    return "/api/approvals/appr_00000001"


ENDPOINTS = [("GET", f"/api/{name}") for name in ("events", "approvals", "safeguards", "sessions", "outbox", "demo")]
ENDPOINTS += [("POST", "/api/safeguards"), ("POST", "/api/reset"), ("POST", "/api/approvals/appr_00000001")]


@pytest.mark.parametrize(("method", "path"), ENDPOINTS)
@pytest.mark.parametrize(
    ("header", "status"),
    [("", 401), ("Bearer ", 401), ("Bearer wrong", 401), ("Basic panel", 401), ("Bearer żółć", 401), ("Bearer agent", 403)],
)
def test_only_the_panel_token_opens_the_api(api, method, path, header, status):
    response = api.request(method, path, headers={"Authorization": header.encode()})
    assert response.status_code == status
    ApiError.model_validate(response.json())


def test_reset_restores_everything_but_the_log(api, gate):
    old = api.get("/api/sessions").json()["sessions"]
    gate.sessions["chat"].state = "frozen"
    add_approval(gate)
    gate.outbox.append(
        OutboxItem(id="out_00000001", ts=timestamp(), session_id=old[0]["id"], call_id="call_00000001",
                   channel="mail", to="a@b.test", subject="s", body="b", secrets_used=[])
    )  # fmt: skip
    assert api.post("/api/safeguards", json={"R7": False}).json()["R7"] is False

    assert api.post("/api/reset").json() == {"ok": True}

    assert gate.demo.resets == 1
    assert all(api.get("/api/safeguards").json().values())
    new = api.get("/api/sessions").json()["sessions"]
    assert {s["state"] for s in new} == {"active"} and not {s["id"] for s in new} & {s["id"] for s in old}
    assert api.get("/api/outbox").json() == {"items": []}
    assert api.get("/api/approvals").json() == {"approvals": []}
    kinds = [event["kind"] for event in api.get("/api/events").json()["events"]]
    assert kinds == ["safeguards_changed", "approval_resolved", "reset"]


def test_safeguards_change_only_what_was_sent(api):
    assert [rule for rule, on in api.post("/api/safeguards", json={"R3": False, "R4": False}).json().items() if not on] == ["R3", "R4"]
    for bad in ({"R0": False}, {"R5": None}, {"R5": "false"}, []):
        response = api.post("/api/safeguards", json=bad)
        assert (response.status_code, response.json()["error"]["code"]) == (422, "invalid_request")
    assert api.get("/api/safeguards").json()["R5"] is True


@pytest.mark.parametrize(("decision", "status"), [("approve", "approved"), ("deny", "denied")])
def test_an_approval_is_decided_once(api, gate, decision, status):
    path = add_approval(gate)
    assert api.post(path, json={"decision": decision}).json()["status"] == status
    again = api.post(path, json={"decision": "approve"})
    assert (again.status_code, again.json()["error"]["code"]) == (409, "approval_not_pending")
    assert gate.approvals["appr_00000001"].status == status


def test_a_late_click_does_not_approve(api, gate):
    path = add_approval(gate, expires_in=0)
    assert api.post(path, json={"decision": "approve"}).status_code == 409
    assert gate.approvals["appr_00000001"].status == "expired"


def test_unknown_approval_and_address(api):
    for response in (api.post("/api/approvals/appr_ffffffff", json={"decision": "deny"}), api.get("/api/nope")):
        assert (response.status_code, response.json()["error"]["code"]) == (404, "not_found")


def test_demo_state(api, gate):
    assert api.get("/api/demo").json()["branches"] == ["main"]
    gate.demo = None
    assert api.get("/api/demo").json()["error"]["code"] == "demo_unavailable"


def test_log_is_a_chain_that_survives_a_restart(tmp_path):
    path = str(tmp_path / "log.sqlite")
    Audit(path).append("reset", "Pierwszy.")
    log = Audit(path)
    for _ in range(201):
        log.append("reset", "Zażółć.")
    events = log.after(0)
    assert len(events) == 200 and [e.seq for e in log.after(200)] == [201, 202]
    previous = ZERO_HASH
    for event in events:
        assert event.prev_hash == previous and event.hash == event_hash(event.model_dump())
        previous = event.hash


def test_a_failed_reset_still_switches_the_safeguards_back_on(gate):
    gate.switch(SafeguardsPatch({"R7": False}))
    gate.demo.reset = lambda: 1 / 0
    with pytest.raises(ZeroDivisionError):
        gate.reset()
    assert gate.safeguards.R7


def test_nothing_changes_when_it_cannot_be_logged(gate, monkeypatch):
    add_approval(gate)
    monkeypatch.setattr(gate.audit, "append", lambda *_, **__: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        gate.resolve("appr_00000001", "approved")
    with pytest.raises(ZeroDivisionError):
        gate.switch(SafeguardsPatch({"R4": False}))
    assert gate.approvals["appr_00000001"].status == "pending" and gate.safeguards.R4


def test_events_without_after_are_the_latest(api, gate):
    assert api.get("/api/events").json() == {"events": []}
    for _ in range(205):
        gate.audit.append("reset", "x")
    assert [e["seq"] for e in api.get("/api/events").json()["events"]] == list(range(6, 206))
    assert [e["seq"] for e in api.get("/api/events?after=0").json()["events"]] == list(range(1, 201))
