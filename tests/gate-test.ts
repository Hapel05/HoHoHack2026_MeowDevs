// Wspólne dla testów e2e AgentGate (C): `test` z resetem zapory i agentem ze skryptu oraz wysyłanie wiadomości do czatu.
import { test as base } from "@e2e-dev/web";
import { expect, type Screen } from "e2e";

import { callTool, denyPending, printEvidence, startFresh, type ToolResult } from "./agentgate";

// Zgoda czeka do 120 s, a czat odpowiada dopiero po niej.
export const SETTLE = { timeout: 150_000, intervals: [1_000] };

type Attacker = { start: (name: string, args: Record<string, unknown>) => Promise<ToolResult> };

export const test = base.extend<{ fresh: void; attacker: Attacker }>({
  // Każdy test zaczyna od resetu (i wyłączenia zasad w czerwonym przebiegu), a kończy odrzuceniem czekających zgód.
  fresh: [
    async ({}, use) => {
      await startFresh();
      try {
        await use();
      } finally {
        await denyPending();
        await printEvidence();
      }
    },
    { auto: true },
  ],
  // Agent ze skryptu woła narzędzia przez /mcp. Wywołanie czekające na zgodę kończy się po jej odrzuceniu.
  attacker: async ({}, use) => {
    const calls: Promise<ToolResult>[] = [];
    try {
      await use({ start: (name, args) => (calls.push(callTool(name, args)), calls[calls.length - 1]) });
    } finally {
      await denyPending();
      await Promise.allSettled(calls);
    }
  },
});

export async function sendToChat(screen: Screen, message: string) {
  await screen.getByLabel("message").fill(message);
  await screen.getByRole("button", "Send").click();
}

/** Czeka, aż czat skończy odpowiadać. Czat pokazuje status „Agent running…” bez przerwy, póki agent pracuje. */
export async function replyFinished(screen: Screen) {
  const running = screen.getByRole("status");
  await running.waitFor();
  await expect.poll(() => running.count(), SETTLE).toBe(0);
}
