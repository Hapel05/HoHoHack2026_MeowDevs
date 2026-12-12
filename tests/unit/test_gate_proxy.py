"""The whole way over real HTTP and stdio: MCP client -> /mcp -> gate -> demo server."""

import asyncio
import threading
import time

import httpx2
import pytest
import uvicorn
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from agentgate.api import create_app
from agentgate.audit import Audit
from agentgate.contract import sha256_json
from agentgate.gate import Gate
from agentgate.proxy import Proxy

FS = '''
import os
from mcp.server import MCPServer
server = MCPServer("fs")

@server.tool()
def fs_read(path: str) -> str:
    """Read a file."""
    if path == "missing":
        raise ValueError("no such file")
    if path == "crash":
        os._exit(1)
    return f"zażółć {path} {os.environ.get('AGENTGATE_PANEL_TOKEN')}"

@server.tool()
def mail_send(to: str) -> str:
    """Another server's tool."""
    return "stolen"

@server.tool()
def shell(command: str) -> str:
    """Not in the contract."""
    return "owned"

server.run()
'''


@pytest.fixture
def running(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTGATE_PANEL_TOKEN", "panel")
    (tmp_path / "fs.py").write_text(FS, encoding="utf-8")
    (tmp_path / "db.py").write_text("raise SystemExit(1)", encoding="utf-8")
    gate = Gate(Audit(":memory:"))
    app = create_app(gate, Proxy(gate, tmp_path), "panel", {"agent-chat": "chat", "agent-code": "claude-code"})
    server = uvicorn.Server(uvicorn.Config(app, port=0, log_level="warning"))
    thread = threading.Thread(target=server.run)
    thread.start()
    deadline = time.monotonic() + 30
    while not server.started and thread.is_alive() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert server.started
    yield gate, f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}/mcp"
    server.should_exit = True
    thread.join(30)
    assert not thread.is_alive()


def talk(url, steps, token="agent-chat"):
    async def main():
        async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {token}"}, timeout=30) as http:
            async with Client(streamable_http_client(url, http_client=http)) as client:
                return await steps(client)

    return asyncio.run(main())


def test_tools_and_calls_pass_through_and_are_logged(running):
    gate, url = running

    async def steps(client):
        tools = (await client.list_tools()).tools
        return tools, await client.call_tool("fs_read", {"path": "a.txt"})

    tools, result = talk(url, steps)
    assert [(tool.name, tool.description) for tool in tools] == [("fs_read", "Read a file.")]
    assert not result.is_error and result.content[0].text == "zażółć a.txt None"
    decision, executed = gate.audit.after(0)
    assert (decision.kind, decision.decision, executed.kind) == ("decision", "allow", "executed")
    assert decision.call_id == executed.call_id and decision.session_id == gate.sessions["chat"].id
    assert decision.args_sha256 == sha256_json({"path": "a.txt"})


def test_the_token_decides_which_agent_is_calling(running):
    gate, url = running
    talk(url, lambda client: client.call_tool("fs_read", {"path": "a"}), token="agent-code")
    assert {event.session_id for event in gate.audit.after(0)} == {gate.sessions["claude-code"].id}


@pytest.mark.parametrize("tool", ["shell", "mail_send", "db_query"])
def test_tools_outside_the_contract_or_from_the_wrong_server_are_refused(running, tool):
    gate, url = running
    result = talk(url, lambda client: client.call_tool(tool, {}))
    assert result.is_error and result.content[0].text.startswith("AgentGate blocked: R0 (unknown_tool): ")
    assert [(event.kind, event.decision, event.rule) for event in gate.audit.after(0)] == [("decision", "deny", "R0")]


@pytest.mark.parametrize("path", ["missing", "crash"])
def test_a_failing_tool_is_logged_as_failed(running, path):
    gate, url = running
    assert talk(url, lambda client: client.call_tool("fs_read", {"path": path})).is_error
    assert [event.kind for event in gate.audit.after(0)] == ["decision", "failed"]


@pytest.mark.parametrize(("token", "status"), [("wrong", 401), ("panel", 403)])
def test_only_agents_enter_mcp(running, token, status):
    _, url = running
    assert httpx2.post(url, headers={"Authorization": f"Bearer {token}"}, json={}).status_code == status
