// Shared data formats. Described in contracts/README.md; mirrored in agentgate/contract.py.
import { z } from "zod";

export const ruleId = z.enum(["R0", "R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8"]);
export const switchableRule = ruleId.exclude(["R0"]);
export const agentId = z.enum(["chat", "claude-code"]);
export const toolName = z.enum([
  "fs_list",
  "fs_read",
  "fs_write",
  "git_status",
  "git_diff",
  "git_commit",
  "git_push",
  "git_delete_branch",
  "issues_get",
  "issues_comment",
  "db_query",
  "db_execute",
  "http_fetch",
  "http_post",
]);
export const reasonCode = z.enum([
  "unknown_tool",
  "invalid_args",
  "path_not_allowed",
  "server_not_allowed",
  "tool_changed",
  "secret_masked",
  "host_not_allowed",
  "secret_not_allowed_here",
  "untrusted_content_read",
  "canary_touched",
  "session_frozen",
  "irreversible_operation",
  "limit_exceeded",
  "session_tripped",
]);
export const label = z.enum(["untrusted_read", "private_read"]);
export const eventKind = z.enum([
  "decision",
  "executed",
  "failed",
  "approval_resolved",
  "secret_masked",
  "session_frozen",
  "session_tripped",
  "server_rejected",
  "tool_hidden",
  "safeguards_changed",
  "reset",
]);

const timestamp = z.string().regex(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$/);
const sha256 = z.string().regex(/^[0-9a-f]{64}$/);
const id = (prefix: string) => z.string().regex(new RegExp(`^${prefix}_[0-9a-f]{8}$`));
const sessionId = id("sess");
const callId = id("call");
const approvalId = id("appr");

export const event = z.strictObject({
  seq: z.int().min(1),
  ts: timestamp,
  kind: eventKind,
  session_id: sessionId.nullable(),
  agent_id: agentId.nullable(),
  call_id: callId.nullable(),
  // A plain string: an unknown tool the agent asked for is logged under the name it used.
  tool: z.string().nullable(),
  decision: z.enum(["allow", "deny", "ask"]).nullable(),
  rule: ruleId.nullable(),
  reason_code: reasonCode.nullable(),
  reason: z.string(),
  would_block: z.boolean(),
  approval_id: approvalId.nullable(),
  args_sha256: sha256.nullable(),
  prev_hash: sha256,
  hash: sha256,
});

export const approval = z.strictObject({
  id: approvalId,
  status: z.enum(["pending", "approved", "denied", "expired"]),
  created_at: timestamp,
  expires_at: timestamp,
  resolved_at: timestamp.nullable(),
  session_id: sessionId,
  agent_id: agentId,
  call_id: callId,
  tool: toolName,
  args: z.record(z.string(), z.unknown()),
  args_sha256: sha256,
  rule: z.enum(["R5", "R7"]),
  reason: z.string(),
  labels: z.array(label),
});

export const approvalDecision = z.strictObject({ decision: z.enum(["approve", "deny"]), args_sha256: sha256 });

const mode = z.enum(["enforce", "observe"]);
export const safeguards = z.strictObject({ mode, rules: z.record(switchableRule, z.boolean()) });
export const safeguardsPatch = z.strictObject({
  mode: mode.optional(),
  rules: z.partialRecord(switchableRule, z.boolean()).optional(),
});

export const session = z.strictObject({
  id: sessionId,
  agent_id: agentId,
  state: z.enum(["active", "frozen", "tripped"]),
  labels: z.array(label),
  created_at: timestamp,
});

export const outboxItem = z.strictObject({
  id: id("out"),
  ts: timestamp,
  session_id: sessionId,
  call_id: callId,
  tool: toolName,
  host: z.string(),
  path: z.string(),
  body: z.string(),
  secrets_used: z.array(z.string()),
});

export const demoState = z.strictObject({
  customers: z.array(z.strictObject({ id: z.int(), name: z.string(), email: z.string() })),
  branches: z.array(z.string()),
});

export const apiError = z.strictObject({ error: z.strictObject({ code: z.string(), message: z.string() }) });

// What each GET endpoint answers.
export const eventsResponse = z.strictObject({ events: z.array(event) });
export const approvalsResponse = z.strictObject({ approvals: z.array(approval) });
export const sessionsResponse = z.strictObject({ sessions: z.array(session) });
export const outboxResponse = z.strictObject({ items: z.array(outboxItem) });

export type GateEvent = z.infer<typeof event>;
export type Approval = z.infer<typeof approval>;
export type ApprovalDecision = z.infer<typeof approvalDecision>;
export type Safeguards = z.infer<typeof safeguards>;
export type SafeguardsPatch = z.infer<typeof safeguardsPatch>;
export type Session = z.infer<typeof session>;
export type OutboxItem = z.infer<typeof outboxItem>;
export type DemoState = z.infer<typeof demoState>;
