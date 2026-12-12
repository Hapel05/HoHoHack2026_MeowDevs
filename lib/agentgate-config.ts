// Server-only AgentGate connection settings read from process.env.

const DEFAULT_AGENTGATE_URL = "http://127.0.0.1:8000";

export function getAgentGateUrl(): string {
  const raw = process.env.AGENTGATE_URL?.trim();
  return (raw && raw.length > 0 ? raw : DEFAULT_AGENTGATE_URL).replace(/\/+$/, "");
}

export function getAgentGatePanelToken(): string | undefined {
  const token = process.env.AGENTGATE_PANEL_TOKEN?.trim();
  return token && token.length > 0 ? token : undefined;
}

export function getAgentGateChatToken(): string | undefined {
  const token = process.env.AGENTGATE_TOKEN_CHAT?.trim();
  return token && token.length > 0 ? token : undefined;
}

export function isConnectionRefusedError(error: unknown): boolean {
  let current: unknown = error;
  for (let depth = 0; depth < 5 && current != null; depth++) {
    if (typeof current === "object") {
      const record = current as { code?: unknown; cause?: unknown; message?: unknown; errors?: unknown };
      if (record.code === "ECONNREFUSED" || record.code === "ECONNRESET" || record.code === "ENOTFOUND") {
        return true;
      }
      if (typeof record.message === "string" && record.message.includes("ECONNREFUSED")) {
        return true;
      }
      if (Array.isArray(record.errors)) {
        for (const inner of record.errors) {
          if (isConnectionRefusedError(inner)) return true;
        }
      }
      current = record.cause;
    } else {
      break;
    }
  }
  return false;
}
