import { anthropic } from "@ai-sdk/anthropic";
import { createMCPClient, type MCPClient } from "@ai-sdk/mcp";
import {
  convertToModelMessages,
  createUIMessageStreamResponse,
  isStepCount,
  streamText,
  toUIMessageStream,
  validateUIMessages,
  type ToolSet,
} from "ai";

import { getAgentGateChatToken, getAgentGateUrl, isConnectionRefusedError } from "@/lib/agentgate-config";
import { INSTRUCTIONS, MODEL, type ChatMessage } from "@/lib/assistant";

export const maxDuration = 180;

// Approvals can wait up to 120s (contracts/README.md); keep MCP timeout >= 130s.
const MCP_REQUEST_TIMEOUT_MS = 135_000;
const MAX_TOOL_STEPS = 15;

export async function POST(request: Request) {
  let mcpClient: MCPClient | null = null;
  let closed = false;

  const closeMcpClient = async () => {
    if (closed || !mcpClient) return;
    closed = true;
    const client = mcpClient;
    mcpClient = null;
    try {
      await client.close();
    } catch (closeError) {
      console.error("Failed to close MCP client:", closeError);
    }
  };

  try {
    const body = (await request.json()) as { messages?: unknown };
    const messages = await validateUIMessages<ChatMessage>({ messages: body.messages });

    const chatToken = getAgentGateChatToken();
    const headers: Record<string, string> = {};
    if (chatToken) {
      headers.Authorization = `Bearer ${chatToken}`;
    }

    mcpClient = await createMCPClient({
      clientName: "agentgate-chat",
      transport: {
        type: "http",
        url: `${getAgentGateUrl()}/mcp`,
        headers,
        fetch: (input, init) => {
          const timeoutSignal = AbortSignal.timeout(MCP_REQUEST_TIMEOUT_MS);
          const signal = init?.signal ? AbortSignal.any([init.signal, timeoutSignal]) : timeoutSignal;
          return fetch(input, { ...init, signal });
        },
      },
    });

    const tools = await mcpClient.tools();

    const result = streamText({
      model: anthropic(MODEL),
      instructions: INSTRUCTIONS,
      messages: await convertToModelMessages(messages),
      tools: tools as unknown as ToolSet,
      stopWhen: isStepCount(MAX_TOOL_STEPS),
      maxOutputTokens: 8000,
      onFinish: closeMcpClient,
      onAbort: closeMcpClient,
      onError: async ({ error }) => {
        console.error("Chat stream error:", error);
        await closeMcpClient();
      },
    });

    const generationIds: string[] = [];

    return createUIMessageStreamResponse({
      stream: toUIMessageStream({
        stream: result.stream,
        originalMessages: messages,
        messageMetadata: ({ part }) => {
          if (part.type !== "finish-step") return;
          const id = part.providerMetadata?.gateway?.generationId;
          if (typeof id === "string") generationIds.push(id);
          return { generationIds: [...generationIds] };
        },
        onError: (error) => {
          console.error(error);
          return "Wystąpił błąd podczas generowania odpowiedzi.";
        },
      }),
    });
  } catch (error) {
    await closeMcpClient();
    if (isConnectionRefusedError(error)) {
      return Response.json({ error: "AgentGate backend offline" }, { status: 503 });
    }
    console.error("Chat route error:", error);
    return Response.json({ error: "Chat request failed" }, { status: 500 });
  }
}
