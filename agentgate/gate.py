"""What the gate knows right now: sessions, safeguards, approvals and the outbox."""

import asyncio
import secrets
import time
from collections import deque
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol, get_args

from agentgate.audit import Audit, timestamp
from agentgate.contract import (
    CONTRACT,
    AgentId,
    Approval,
    DemoState,
    OutboxItem,
    Safeguards,
    SafeguardsPatch,
    Session,
    SwitchableRule,
)


class Demo(Protocol):
    """demo/state.py"""

    def reset(self) -> None: ...
    def read(self) -> dict: ...


class ApprovalNotPending(Exception):
    pass


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(4)}"


class Gate:
    # shortcut: one process, and all but the event log is lost on restart; store it in SQLite to survive one.
    def __init__(self, audit: Audit, demo: Demo | None = None) -> None:
        self.audit = audit
        self.demo = demo
        self._waiting: dict[str, asyncio.Event] = {}
        self._start_clean()

    def _start_clean(self) -> None:
        now = timestamp()
        self.sessions = {
            agent: Session(id=new_id("sess"), agent_id=agent, state="active", labels=[], created_at=now)
            for agent in get_args(AgentId)
        }
        self.safeguards = Safeguards(**dict.fromkeys(get_args(SwitchableRule), True))
        self.risky_calls = {agent: deque(maxlen=CONTRACT["limits"]["breaker_max_calls"]) for agent in self.sessions}
        self.approvals: dict[str, Approval] = {}
        self.outbox: list[OutboxItem] = []

    def switch(self, patch: SafeguardsPatch) -> Safeguards:
        changed = self.safeguards.model_copy(update=patch.root)
        off = [rule for rule, on in changed.model_dump().items() if not on]
        # Log first, here and below: a change that cannot be logged must not happen.
        self.audit.append("safeguards_changed", f"Wyłączone zasady: {', '.join(off) or 'brak'}.")
        self.safeguards = changed
        return changed

    def stop(self, session: Session, call: dict[str, Any], state: str, code: str, reason: str) -> None:
        """Shut an agent out of every tool, as frozen (R6) or tripped (R8). Only a reset lets it back in."""
        self.audit.append(f"session_{state}", reason, **call, rule=CONTRACT["reason_codes"][code], reason_code=code)
        session.state = state

    def too_many(self, agent_id: AgentId) -> bool:
        """R8: count one more sending or deleting call; True when it goes over the limit."""
        calls, now = self.risky_calls[agent_id], time.monotonic()
        over = len(calls) == calls.maxlen and now - calls[0] < CONTRACT["limits"]["breaker_window_s"]
        calls.append(now)
        return over

    async def ask(self, call: dict[str, Any], args: dict[str, Any], rule: str, code: str, reason: str) -> Approval:
        """Hold a tool call until a person decides. Comes back approved, denied or expired, never pending."""
        now, limit = datetime.now(UTC), CONTRACT["limits"]["approval_timeout_s"]
        approval = Approval(
            **call,
            id=new_id("appr"),
            status="pending",
            created_at=timestamp(now),
            expires_at=timestamp(now + timedelta(seconds=limit)),
            resolved_at=None,
            args=args,
            rule=rule,
            reason=reason,
            labels=list(self.sessions[call["agent_id"]].labels),
        )
        self.audit.append(
            "decision", reason, **call, decision="ask", rule=rule, reason_code=code, approval_id=approval.id
        )
        self.approvals[approval.id] = approval
        decided = self._waiting[approval.id] = asyncio.Event()
        try:
            await asyncio.wait_for(decided.wait(), limit)
        except TimeoutError:
            pass
        finally:
            # Also when the agent hangs up: nobody may approve a call that no longer waits.
            del self._waiting[approval.id]
            if approval.status == "pending":
                self.resolve(approval.id, "expired")
        return approval

    def resolve(self, approval_id: str, status: str) -> Approval:
        """Close a pending approval as approved, denied or expired. KeyError if there is no such approval."""
        approval = self.approvals[approval_id]
        if approval.status != "pending":
            raise ApprovalNotPending
        # A late click must not approve, even if nothing has marked the approval expired yet.
        if status != "expired" and timestamp() >= approval.expires_at:
            self.resolve(approval_id, "expired")
            raise ApprovalNotPending
        self.audit.append(
            "approval_resolved",
            {"approved": "Człowiek zatwierdził.", "denied": "Człowiek odrzucił.", "expired": "Brak decyzji na czas."}[
                status
            ],
            session_id=approval.session_id,
            agent_id=approval.agent_id,
            call_id=approval.call_id,
            tool=approval.tool,
            rule=approval.rule,
            approval_id=approval.id,
            args_sha256=approval.args_sha256,
        )
        approval.status = status
        approval.resolved_at = timestamp()
        if approval_id in self._waiting:
            self._waiting[approval_id].set()
        return approval

    def read_demo(self) -> DemoState | None:
        return DemoState.model_validate(self.demo.read()) if self.demo else None

    def reset(self) -> None:
        for approval in list(self.approvals.values()):
            if approval.status == "pending":
                self.resolve(approval.id, "expired")
        # Before the demo data: if that fails, the safeguards are already back on.
        self._start_clean()
        if self.demo:
            self.demo.reset()
        self.audit.append("reset", "Reset demo." if self.demo else "Reset zapory; brak demo/state.py.")
