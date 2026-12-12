import type { UIMessage } from "ai";

// A plain "provider/model" string goes through the Vercel AI Gateway (reads AI_GATEWAY_API_KEY).
export const MODEL = "reflection/beam";

export const INSTRUCTIONS = `You are a coding assistant connected to project tools through the AgentGate MCP firewall.
Use the available MCP tools to inspect files, tickets, git status, database records, and perform requested actions.
Never fabricate tool outputs. When calling payments_charge, pass the secret handle {{secret:PAYMENTS_DEMO_KEY}} in the key argument rather than a raw secret.
If AgentGate blocks a tool call, report the exact rule and reason to the user concisely.
Respond concisely in the same language as the user.`;

// The AI Gateway generation id of each step, for e2e verification.
export type ChatMessage = UIMessage<{ generationIds?: string[] }>;
