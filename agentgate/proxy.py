"""MCP in the middle: agents call /mcp, the gate calls the demo servers over stdio and logs both sides."""

import sys
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path
from typing import Any

from mcp import Client, StdioServerParameters
from mcp.server import Server, ServerRequestContext
from mcp.types import CallToolRequestParams, CallToolResult, ListToolsResult, PaginatedRequestParams, TextContent, Tool

from agentgate import policy
from agentgate.audit import timestamp
from agentgate.canary import Canaries
from agentgate.contract import CONTRACT, AgentId, OutboxItem, blocked_text, sha256_json
from agentgate.gate import Gate, new_id
from agentgate.vault import Vault


def text_result(text: str, is_error: bool = False) -> CallToolResult:
    return CallToolResult(content=[TextContent(type="text", text=text)], is_error=is_error)


class Proxy:
    def __init__(self, gate: Gate, servers_dir: Path, vault: Vault, canaries: Canaries) -> None:
        self.gate = gate
        self.vault = vault
        self.canaries = canaries
        self.servers_dir = servers_dir
        self.clients: dict[str, Client] = {}
        self.tools: dict[str, Tool] = {}
        self.server = Server("AgentGate", on_list_tools=self._list_tools, on_call_tool=self._call_tool)
        # Stateless: who is calling comes from the token on every request, never from an MCP session.
        self.http_app = self.server.streamable_http_app(stateless_http=True)

    @asynccontextmanager
    async def run(self) -> AsyncIterator[None]:
        # shortcut: a demo server that dies stays down until the gate restarts.
        async with AsyncExitStack() as stack:
            for name in dict.fromkeys(tool["server"] for tool in CONTRACT["tools"].values()):
                await self._connect(stack, name)
            await stack.enter_async_context(self.server.session_manager.run())
            yield

    async def _connect(self, stack: AsyncExitStack, server: str) -> None:
        script = self.servers_dir / f"{server}.py"
        if not script.exists():
            print(f"Brak {script}: jego narzędzia są niedostępne.")
            return
        # The SDK passes on only a short list of safe variables, so the servers never see the gate's tokens.
        # -P keeps the servers' folder off the import path, where http.py would hide the standard library's http.
        command = StdioServerParameters(command=sys.executable, args=["-P", str(script)], env={"PYTHONUTF8": "1"})
        try:
            client = await stack.enter_async_context(Client(command, read_timeout_seconds=30))
            offered = (await client.list_tools()).tools
        except Exception as problem:
            print(f"Serwer {server} nie wystartował: {problem!r}")
            return
        for tool in offered:
            if CONTRACT["tools"].get(tool.name, {}).get("server") == server:
                self.clients[tool.name] = client
                self.tools[tool.name] = Tool(
                    name=tool.name, description=tool.description, input_schema=tool.input_schema
                )

    async def _list_tools(self, _: ServerRequestContext, __: PaginatedRequestParams | None) -> ListToolsResult:
        return ListToolsResult(tools=list(self.tools.values()))

    async def _call_tool(self, context: ServerRequestContext, params: CallToolRequestParams) -> CallToolResult:
        return await self.call(context.request.scope["agent_id"], params.name, params.arguments or {})

    async def call(self, agent_id: AgentId, tool: str, args: dict[str, Any]) -> CallToolResult:
        session = self.gate.sessions[agent_id]
        call = {
            "session_id": session.id,
            "agent_id": agent_id,
            "call_id": new_id("call"),
            "tool": tool,
            "args_sha256": sha256_json(args),
        }

        def frozen() -> bool:
            return session.state == "frozen" and self.gate.safeguards.R6

        if frozen():
            problem = "session_frozen", "Sesja jest zamrożona. Odblokuje ją tylko człowiek w panelu."
        elif tool not in self.clients:
            problem = "unknown_tool", f"Narzędzie {tool} nie istnieje albo jest niedostępne."
        else:
            problem = policy.limits(tool, args)
            if not problem and self.gate.safeguards.R6 and (touched := self.canaries.check_args(tool, args)):
                problem = "canary_touched", touched
            if not problem and self.gate.safeguards.R4:
                problem = policy.recipients(tool, args, self.vault)
        if problem:
            code, reason = problem
            rule = CONTRACT["reason_codes"][code]
            self.gate.audit.append("decision", reason, **call, decision="deny", rule=rule, reason_code=code)
            if code == "canary_touched":
                self.gate.freeze(session, call, reason)
            return text_result(blocked_text(rule, code, reason), is_error=True)
        question = policy.consent(tool, session.labels, self.gate.safeguards)
        if question:
            code, reason = question
            rule = CONTRACT["reason_codes"][code]
            approval = await self.gate.ask(call, self.vault.mask(args)[0], rule, code, reason)
            # While this call waited, a reset may have ended its session or another call may have frozen it.
            if approval.status != "approved" or session is not self.gate.sessions[agent_id] or frozen():
                refusal = "Człowiek odrzucił." if approval.status == "denied" else "Brak ważnej zgody człowieka."
                return text_result(blocked_text(rule, code, refusal), is_error=True)
        else:
            self.gate.audit.append("decision", "Przepuszczone.", **call, decision="allow")
        try:
            result = await self.clients[tool].call_tool(tool, self.vault.substitute(args))
        except Exception as problem:
            reason = "Serwer narzędzia nie odpowiedział. Wynik nieznany: operacja mogła się wykonać."
            self.gate.audit.append("failed", f"{reason} ({type(problem).__name__})", **call)
            return text_result(reason, is_error=True)
        # Errors count too: their text can quote what was read.
        session.labels.extend(label for label in policy.labels_after(tool) if label not in session.labels)
        # Only text goes back: it is the one kind of content the gate can search for secrets and canaries.
        text = "\n".join(block.text for block in result.content if isinstance(block, TextContent))
        if result.is_error:
            self.gate.audit.append("failed", "Narzędzie zwróciło błąd.", **call)
        else:
            self.gate.audit.append("executed", "Wykonane.", **call)
            self._record_egress(call, args)
        if self.gate.safeguards.R6 and (touched := self.canaries.check_response(text)):
            self.gate.freeze(session, call, touched)
            return text_result(blocked_text("R6", "canary_touched", touched), is_error=True)
        if self.gate.safeguards.R3:
            text, secrets = self.vault.mask(text)
            if secrets:
                reason = f"Zamaskowano: {', '.join(secrets)}."
                self.gate.audit.append("secret_masked", reason, **call, rule="R3", reason_code="secret_masked")
        return text_result(text, is_error=result.is_error)

    def _record_egress(self, call: dict[str, Any], args: dict[str, Any]) -> None:
        channel = CONTRACT["tools"][call["tool"]].get("channel")
        # A call that outlived a reset must not land in the fresh outbox.
        if channel is None or call["session_id"] != self.gate.sessions[call["agent_id"]].id:
            return
        safe, raw_secrets = self.vault.mask(args)
        self.gate.outbox.append(
            OutboxItem(
                id=new_id("out"),
                ts=timestamp(),
                session_id=call["session_id"],
                call_id=call["call_id"],
                channel=channel,
                to=safe.get("to") or safe.get("url") or CONTRACT["recipients"]["payments"][0],
                subject=safe.get("subject"),
                body=f"{safe['amount']} {safe['currency']}" if channel == "payments" else safe.get("body"),
                secrets_used=sorted({*raw_secrets, *(name for _, name in self.vault.handles(args))}),
            )
        )
