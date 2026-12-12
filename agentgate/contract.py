"""Shared data formats. Described in contracts/README.md; mirrored in lib/agentgate-contract.ts."""

import hashlib
import json
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

CONTRACT: dict[str, Any] = json.loads(
    (Path(__file__).parent.parent / "contracts" / "contract.json").read_text(encoding="utf-8")
)
ZERO_HASH = "0" * 64

RuleId = Literal["R0", "R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8"]
SwitchableRule = Literal["R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8"]
AgentId = Literal["chat", "claude-code"]
ToolName = Literal[
    "fs_list", "fs_read", "fs_write",
    "git_status", "git_diff", "git_commit", "git_push", "git_delete_branch",
    "issues_get", "issues_comment",
    "db_query", "db_execute",
    "http_fetch", "http_post",
]  # fmt: skip
ReasonCode = Literal[
    "unknown_tool", "invalid_args", "path_not_allowed",
    "server_not_allowed", "tool_changed", "secret_masked",
    "host_not_allowed", "secret_not_allowed_here", "untrusted_content_read",
    "canary_touched", "session_frozen", "irreversible_operation",
    "limit_exceeded", "session_tripped",
]  # fmt: skip
Decision = Literal["allow", "deny", "ask"]
Label = Literal["untrusted_read", "private_read"]
SessionState = Literal["active", "frozen", "tripped"]
ApprovalStatus = Literal["pending", "approved", "denied", "expired"]
EventKind = Literal[
    "decision", "executed", "failed", "approval_resolved", "secret_masked",
    "session_frozen", "session_tripped", "server_rejected", "tool_hidden",
    "safeguards_changed", "reset",
]  # fmt: skip

Timestamp = Annotated[str, StringConstraints(pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$")]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
SessionId = Annotated[str, StringConstraints(pattern=r"^sess_[0-9a-f]{8}$")]
CallId = Annotated[str, StringConstraints(pattern=r"^call_[0-9a-f]{8}$")]
ApprovalId = Annotated[str, StringConstraints(pattern=r"^appr_[0-9a-f]{8}$")]
OutboxId = Annotated[str, StringConstraints(pattern=r"^out_[0-9a-f]{8}$")]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Event(Model):
    seq: int = Field(ge=1)
    ts: Timestamp
    kind: EventKind
    session_id: SessionId | None
    agent_id: AgentId | None
    call_id: CallId | None
    # A plain string: an unknown tool the agent asked for is logged under the name it used.
    tool: str | None
    decision: Decision | None
    rule: RuleId | None
    reason_code: ReasonCode | None
    reason: str
    would_block: bool
    approval_id: ApprovalId | None
    args_sha256: Sha256 | None
    prev_hash: Sha256
    hash: Sha256


class Approval(Model):
    id: ApprovalId
    status: ApprovalStatus
    created_at: Timestamp
    expires_at: Timestamp
    resolved_at: Timestamp | None
    session_id: SessionId
    agent_id: AgentId
    call_id: CallId
    tool: ToolName
    args: dict[str, Any]
    args_sha256: Sha256
    rule: Literal["R5", "R7"]
    reason: str
    labels: list[Label]


class ApprovalDecision(Model):
    decision: Literal["approve", "deny"]
    args_sha256: Sha256


class SafeguardRules(Model):
    R1: bool
    R2: bool
    R3: bool
    R4: bool
    R5: bool
    R6: bool
    R7: bool
    R8: bool


class Safeguards(Model):
    mode: Literal["enforce", "observe"]
    rules: SafeguardRules


class SafeguardsPatch(Model):
    """Send only what changes. A missing field reads as None; an explicit null is refused."""

    mode: Literal["enforce", "observe"] = None  # type: ignore[assignment]
    rules: dict[SwitchableRule, bool] = None  # type: ignore[assignment]


class Session(Model):
    id: SessionId
    agent_id: AgentId
    state: SessionState
    labels: list[Label]
    created_at: Timestamp


class OutboxItem(Model):
    id: OutboxId
    ts: Timestamp
    session_id: SessionId
    call_id: CallId
    tool: ToolName
    host: str
    path: str
    body: str
    secrets_used: list[str]


class Customer(Model):
    id: int
    name: str
    email: str


class DemoState(Model):
    customers: list[Customer]
    branches: list[str]


class ErrorBody(Model):
    code: str
    message: str


class ApiError(Model):
    error: ErrorBody


# What each GET endpoint answers.
class EventsResponse(Model):
    events: list[Event]


class ApprovalsResponse(Model):
    approvals: list[Approval]


class SessionsResponse(Model):
    sessions: list[Session]


class OutboxResponse(Model):
    items: list[OutboxItem]


def canonical_json(value: Any) -> str:
    """Sorted keys, no spaces, real UTF-8 characters: the only text we ever hash."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def sha256_json(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def event_hash(event: dict[str, Any]) -> str:
    """Hash of every field except `hash` itself; `prev_hash` is included, which makes the chain."""
    return sha256_json({key: value for key, value in event.items() if key != "hash"})


def blocked_text(rule: RuleId, reason_code: ReasonCode, reason: str) -> str:
    """The text an agent gets in an MCP tool error."""
    return f"AgentGate blocked: {rule} ({reason_code}): {reason}"
