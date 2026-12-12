import type { Approval, GateEvent, Safeguards, Session } from "@/lib/agentgate-contract";

export const SWITCHABLE_RULES = ["R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8"] as const;
export type SwitchableRule = (typeof SWITCHABLE_RULES)[number];

export const RULE_LABELS: Record<"R0" | SwitchableRule, string> = {
  R0: "Fixed tool boundaries",
  R1: "Trusted servers",
  R2: "Pinned tool descriptions",
  R3: "Secret vault",
  R4: "Egress allowlist",
  R5: "Untrusted content approval",
  R6: "Canary protection",
  R7: "Irreversible action approval",
  R8: "Rate limit",
};

export type ConnectionState = "loading" | "online" | "offline" | "error";

export type MascotState = {
  asset: string;
  alt: string;
  headline: string;
  subtitle: string;
  tone: "neutral" | "good" | "warn" | "bad";
};

function getEventsSinceLastReset(events: GateEvent[]): GateEvent[] {
  let lastResetIdx = -1;
  for (let i = events.length - 1; i >= 0; i--) {
    if (events[i].kind === "reset") {
      lastResetIdx = i;
      break;
    }
  }
  return lastResetIdx >= 0 ? events.slice(lastResetIdx + 1) : events;
}

/**
 * Derives the Meowwall mascot expression strictly from real backend data.
 * Priority: offline/error -> locked session (R6/R8) -> disabled safeguards -> pending approval -> recent blocked/allowed event -> active patrol.
 */
export function deriveMascotState({
  connection,
  bannerError,
  sessions,
  safeguards,
  approvals,
  events,
}: {
  connection: ConnectionState;
  bannerError: string | null;
  sessions: Session[];
  safeguards: Safeguards | null;
  approvals: Approval[];
  events: GateEvent[];
}): MascotState {
  if (connection === "loading") {
    return {
      asset: "/meowwall/cat-off-duty.svg",
      alt: "Meowwall connecting to gateway",
      headline: "Connecting…",
      subtitle: "Querying live Meowwall gateway status on /api/gate/*",
      tone: "neutral",
    };
  }

  if (connection === "offline" || connection === "error") {
    return {
      asset: "/meowwall/cat-off-duty.svg",
      alt: "Meowwall gateway unavailable",
      headline: connection === "offline" ? "Gateway offline." : "Gateway auth error.",
      subtitle: bannerError ?? "Protection state unconfirmed — unable to reach Meowwall backend",
      tone: "bad",
    };
  }

  const chatSession = sessions.find((s) => s.agent_id === "chat");
  const frozenSession = (chatSession?.state === "frozen" ? chatSession : undefined) ?? sessions.find((s) => s.state === "frozen");

  if (frozenSession) {
    return {
      asset: "/meowwall/cat-lockdown.svg",
      alt: "Meowwall lockdown",
      headline: "Not on my watch.",
      subtitle: `Canary triggered · ${frozenSession.agent_id} session ${frozenSession.id} locked (R6)`,
      tone: "bad",
    };
  }

  const trippedSession =
    (chatSession?.state === "tripped" ? chatSession : undefined) ?? sessions.find((s) => s.state === "tripped");

  if (trippedSession) {
    return {
      asset: "/meowwall/cat-blocked.svg",
      alt: "Meowwall rate limit tripped",
      headline: "Nice try.",
      subtitle: `Rate limit tripped · ${trippedSession.agent_id} session ${trippedSession.id} halted (R8)`,
      tone: "bad",
    };
  }

  const disabledRules = safeguards ? SWITCHABLE_RULES.filter((rule) => !safeguards[rule]) : [];
  if (disabledRules.length > 0) {
    return {
      asset: "/meowwall/cat-off-duty.svg",
      alt: "Meowwall safeguards disabled",
      headline: "Off duty.",
      subtitle: `Safeguards disabled: ${disabledRules.join(", ")} — gateway protection reduced`,
      tone: "warn",
    };
  }

  const pendingApprovals = approvals.filter((a) => a.status === "pending");
  if (pendingApprovals.length > 0) {
    const newest = pendingApprovals[0];
    return {
      asset: "/meowwall/cat-approval.svg",
      alt: "Meowwall awaiting human approval",
      headline: "Your call.",
      subtitle: `Human approval required · ${newest.rule} on ${newest.tool} (${pendingApprovals.length} pending)`,
      tone: "warn",
    };
  }

  const recentEvents = getEventsSinceLastReset(events);
  const relevantEvents = recentEvents.filter(
    (e) =>
      e.kind === "decision" ||
      e.kind === "executed" ||
      e.kind === "session_frozen" ||
      e.kind === "session_tripped" ||
      e.kind === "server_rejected" ||
      e.kind === "tool_hidden",
  );
  const chatRelevant = chatSession ? relevantEvents.filter((e) => e.session_id === chatSession.id) : [];
  const latest = (chatRelevant.length > 0 ? chatRelevant : relevantEvents).at(-1);

  if (latest) {
    const isBlocked =
      latest.decision === "deny" ||
      latest.kind === "session_frozen" ||
      latest.kind === "session_tripped" ||
      latest.kind === "server_rejected" ||
      latest.kind === "tool_hidden";

    if (isBlocked) {
      return {
        asset: "/meowwall/cat-blocked.svg",
        alt: "Meowwall blocked action",
        headline: "Nice try.",
        subtitle: `${latest.rule ? `${latest.rule} · ` : ""}${latest.reason || latest.reason_code || "Action blocked by gateway policy"}`,
        tone: "bad",
      };
    }

    if (latest.decision === "allow" || latest.kind === "executed") {
      return {
        asset: "/meowwall/cat-happy.svg",
        alt: "Meowwall allowed tool call",
        headline: "All clear.",
        subtitle: `${latest.tool ?? latest.kind} allowed by policy${latest.would_block ? " (observe mode · would_block)" : ""}`,
        tone: "good",
      };
    }
  }

  return {
    asset: "/meowwall/cat-neutral.svg",
    alt: "Meowwall on patrol",
    headline: "On patrol.",
    subtitle: "Gateway protection active · 8/8 safeguards enforced on /mcp",
    tone: "good",
  };
}
