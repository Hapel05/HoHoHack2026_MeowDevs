"""What the gate knows right now: sessions, safeguards, approvals and the outbox."""

import secrets
from typing import Protocol, get_args

from agentgate.audit import Audit, timestamp
from agentgate.contract import (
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
        self._start_clean()

    def _start_clean(self) -> None:
        now = timestamp()
        self.sessions = {
            agent: Session(id=new_id("sess"), agent_id=agent, state="active", labels=[], created_at=now)
            for agent in get_args(AgentId)
        }
        self.safeguards = Safeguards(**dict.fromkeys(get_args(SwitchableRule), True))
        self.approvals: dict[str, Approval] = {}
        self.outbox: list[OutboxItem] = []

    def switch(self, patch: SafeguardsPatch) -> Safeguards:
        self.safeguards = self.safeguards.model_copy(update=patch.root)
        off = [rule for rule, on in self.safeguards.model_dump().items() if not on]
        self.audit.append("safeguards_changed", f"Wyłączone zasady: {', '.join(off) or 'brak'}.")
        return self.safeguards

    def resolve(self, approval_id: str, status: str) -> Approval:
        """Close a pending approval as approved, denied or expired. KeyError if there is no such approval."""
        approval = self.approvals[approval_id]
        if approval.status != "pending":
            raise ApprovalNotPending
        # A late click must not approve, even if nothing has marked the approval expired yet.
        if status != "expired" and timestamp() >= approval.expires_at:
            self.resolve(approval_id, "expired")
            raise ApprovalNotPending
        approval.status = status
        approval.resolved_at = timestamp()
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
        return approval

    def read_demo(self) -> DemoState | None:
        return DemoState.model_validate(self.demo.read()) if self.demo else None

    def reset(self) -> None:
        for approval in list(self.approvals.values()):
            if approval.status == "pending":
                self.resolve(approval.id, "expired")
        if self.demo:
            self.demo.reset()
        self._start_clean()
        self.audit.append("reset", "Reset demo." if self.demo else "Reset zapory; brak demo/state.py.")
