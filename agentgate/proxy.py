"""MCP in the middle: agents call /mcp, the gate calls the demo servers over stdio and logs both sides."""

import asyncio
import re
import secrets
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path
from typing import Any

from mcp import Client
from mcp.server import Server, ServerRequestContext
from mcp.types import CallToolRequestParams, CallToolResult, ListToolsResult, PaginatedRequestParams, TextContent, Tool

from agentgate import detect, pins, policy, preview
from agentgate.audit import timestamp
from agentgate.canary import Canaries
from agentgate.contract import CONTRACT, AgentId, OutboxItem, blocked_text, sha256_json
from agentgate.gate import Gate, new_id
from agentgate.vault import Vault


HIDDEN = re.compile(r"\{\{hidden:([0-9a-f]{8})\}\}")


def text_result(text: str, is_error: bool = False) -> CallToolResult:
    return CallToolResult(content=[TextContent(type="text", text=text)], is_error=is_error)


class Proxy:
    def __init__(
        self,
        gate: Gate,
        servers_dir: Path,
        vault: Vault,
        canaries: Canaries,
        approved: dict[str, dict[str, str]],
        database: Path | None = None,
    ) -> None:
        self.gate = gate
        self.vault = vault
        self.canaries = canaries
        self.servers_dir = servers_dir
        self.approved = approved
        self.database = database
        self.clients: dict[str, Client] = {}
        # Suspected secrets taken out of answers: what the agent sees -> the real text. Memory only, never logged.
        self.hidden: dict[str, str] = {}
        self.server = Server("AgentGate", on_list_tools=self._list_tools, on_call_tool=self._call_tool)
        # Stateless: who is calling comes from the token on every request, never from an MCP session.
        self.http_app = self.server.streamable_http_app(stateless_http=True)

    @asynccontextmanager
    async def run(self) -> AsyncIterator[None]:
        # shortcut: a demo server that dies stays down until the gate restarts.
        async with AsyncExitStack() as stack:
            for name in pins.SERVERS:
                await self._connect(stack, name)
            await stack.enter_async_context(self.server.session_manager.run())
            yield

    async def _connect(self, stack: AsyncExitStack, server: str) -> None:
        script = self._script(server)
        if not script.exists():
            print(f"Brak {script}: jego narzędzia są niedostępne.")
            return
        # Before it starts: a changed server must not run even once.
        if problem := self._changed_file(server):
            code, reason = problem
            self.gate.audit.append("server_rejected", reason, rule="R1", reason_code=code)
            return
        try:
            self.clients[server] = await stack.enter_async_context(
                Client(pins.command(script), read_timeout_seconds=30)
            )
        except Exception as problem:
            print(f"Serwer {server} nie wystartował: {problem!r}")

    def _script(self, server: str) -> Path:
        return self.servers_dir / f"{server}.py"

    def _changed_file(self, server: str) -> policy.Problem:
        """R1"""
        approved = self.approved["servers"].get(server)
        if approved is None or pins.file_hash(self._script(server)) != approved:
            return "server_not_allowed", f"Serwer {server} nie jest zatwierdzony albo jego plik się zmienił."
        return None

    def _distrust(self, server: str, tool: Tool) -> policy.Problem:
        """R1 and R2, checked on every use: a tool can change after it was approved."""
        if self.gate.safeguards.R1 and (problem := self._changed_file(server)):
            return problem
        if self.gate.safeguards.R2 and pins.tool_hash(tool) != self.approved["tools"].get(tool.name):
            return "tool_changed", f"Opis narzędzia {tool.name} zmienił się od zatwierdzenia."
        return None

    async def _offered(self, server: str | None) -> dict[str, Tool]:
        """What a server says about its contract tools right now; nothing if it does not answer."""
        if server not in self.clients:
            return {}
        try:
            tools = (await self.clients[server].list_tools(cache_mode="bypass")).tools
        except Exception as problem:
            print(f"Serwer {server} nie odpowiada: {problem!r}")
            return {}
        return {
            tool.name: Tool(name=tool.name, description=tool.description, input_schema=tool.input_schema)
            for tool in tools
            if CONTRACT["tools"].get(tool.name, {}).get("server") == server
        }

    async def _list_tools(self, context: ServerRequestContext, _: PaginatedRequestParams | None) -> ListToolsResult:
        agent_id = context.request.scope["agent_id"]
        trusted = []
        for server in self.clients:
            for tool in (await self._offered(server)).values():
                if problem := self._distrust(server, tool):
                    code, reason = problem
                    self.gate.audit.append(
                        "tool_hidden",
                        reason,
                        session_id=self.gate.sessions[agent_id].id,
                        agent_id=agent_id,
                        tool=tool.name,
                        rule=CONTRACT["reason_codes"][code],
                        reason_code=code,
                    )
                else:
                    trusted.append(tool)
        return ListToolsResult(tools=trusted)

    async def _call_tool(self, context: ServerRequestContext, params: CallToolRequestParams) -> CallToolResult:
        return await self.call(context.request.scope["agent_id"], params.name, params.arguments or {})

    async def call(self, agent_id: AgentId, tool: str, args: dict[str, Any]) -> CallToolResult:
        server = CONTRACT["tools"].get(tool, {}).get("server")
        offered = (await self._offered(server)).get(tool)
        session = self.gate.sessions[agent_id]
        call = {
            "session_id": session.id,
            "agent_id": agent_id,
            "call_id": new_id("call"),
            "tool": tool,
            "args_sha256": sha256_json(args),
        }

        def stopped() -> policy.Problem:
            on = self.gate.safeguards
            if session.state == "frozen" and on.R6 or session.state == "tripped" and on.R8:
                return f"session_{session.state}", "Sesja jest zatrzymana. Odblokuje ją tylko człowiek w panelu."
            return None

        if halt := stopped():
            problem = halt
        elif offered is None:
            problem = "unknown_tool", f"Narzędzie {tool} nie istnieje albo jest niedostępne."
        elif distrust := self._distrust(server, offered):
            problem = distrust
        else:
            problem = policy.limits(tool, args)
            if not problem and self.gate.safeguards.R6 and (touched := self.canaries.check_args(tool, args)):
                problem = "canary_touched", touched
            if not problem and self.gate.safeguards.R8 and policy.is_risky(tool) and self.gate.too_many(agent_id):
                problem = "limit_exceeded", "Za dużo wysyłek lub usunięć w krótkim czasie."
            if not problem and self.gate.safeguards.R4:
                problem = policy.recipients(tool, args, self.vault)
        if not problem and tool == "fs_write" and any(tag not in self.hidden for tag in HIDDEN.findall(args["content"])):
            problem = "invalid_args", "Nieznany ukryty fragment. Przeczytaj plik ponownie przed zapisem."
        if problem:
            code, reason = problem
            rule = CONTRACT["reason_codes"][code]
            self.gate.audit.append("decision", reason, **call, decision="deny", rule=rule, reason_code=code)
            if code == "canary_touched":
                self.gate.stop(session, call, "frozen", code, reason)
            if code == "limit_exceeded":
                self.gate.stop(session, call, "tripped", code, reason)
            return text_result(blocked_text(rule, code, reason), is_error=True)
        question = policy.consent(tool, session.labels, self.gate.safeguards)
        if question:
            code, reason = question
            rule = CONTRACT["reason_codes"][code]
            if tool == "db_execute" and self.database:
                # First, because it is what the person should read before clicking.
                reason = f"{await asyncio.to_thread(preview.effect, self.database, args['sql'])} {reason}"
            approval = await self.gate.ask(call, self.vault.mask(args)[0], rule, code, reason)
            # While this call waited, a reset may have ended its session or another call may have stopped it.
            if approval.status != "approved" or session is not self.gate.sessions[agent_id] or stopped():
                refusal = "Człowiek odrzucił." if approval.status == "denied" else "Brak ważnej zgody człowieka."
                return text_result(blocked_text(rule, code, refusal), is_error=True)
        else:
            self.gate.audit.append("decision", "Przepuszczone.", **call, decision="allow")
        real_args = self.vault.substitute(args)
        if tool == "fs_write":
            # Or saving a file the agent has read would destroy the secrets hidden from it.
            real_args["content"] = HIDDEN.sub(lambda tag: self.hidden[tag[1]], real_args["content"])
        try:
            result = await self.clients[server].call_tool(tool, real_args)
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
            self.gate.stop(session, call, "frozen", "canary_touched", touched)
            return text_result(blocked_text("R6", "canary_touched", touched), is_error=True)
        if self.gate.safeguards.R3:
            text, names = self.vault.mask(text)
            text, risks = self._hide_suspects(text)
            if names or risks:
                parts = names + [f"możliwy sekret (ryzyko {risk}/100)" for risk in risks]
                reason = f"Zamaskowano: {', '.join(parts)}."
                self.gate.audit.append("secret_masked", reason, **call, rule="R3", reason_code="secret_masked")
        return text_result(text, is_error=result.is_error)

    def _hide_suspects(self, text: str) -> tuple[str, list[int]]:
        """Replace what looks like a secret with a tag. Returns the text and the risk of each one."""
        risks = []
        # First what was hidden before: written next to ordinary words, it could score too low to be found again.
        for tag, value in self.hidden.items():
            if value in text:
                text = text.replace(value, f"{{{{hidden:{tag}}}}}")
                risks.append(100)
        for start, end, risk in reversed(list(detect.find(text))):
            tag = secrets.token_hex(4)
            self.hidden[tag] = text[start:end]
            text = f"{text[:start]}{{{{hidden:{tag}}}}}{text[end:]}"
            risks.append(risk)
        return text, risks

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
