"use client";

import { useState } from "react";

import { Chat } from "@/components/chat";
import { GatePanel } from "@/components/gate-panel";
import { MascotStrip } from "@/components/mascot-strip";
import { SiteHeader } from "@/components/site-header";
import { deriveMascotState } from "@/lib/gate-meta";
import { useMeowwallGate } from "@/lib/use-meowwall-gate";

export function WorkspaceShell({ model }: { model: string }) {
  const [chatResetKey, setChatResetKey] = useState(0);
  const gate = useMeowwallGate();

  const chatSession = gate.sessions.find((s) => s.agent_id === "chat");
  const freezeEvent = chatSession
    ? [...gate.events].reverse().find((e) => e.kind === "session_frozen" && e.session_id === chatSession.id)
    : undefined;

  const mascot = deriveMascotState({
    connection: gate.connection,
    bannerError: gate.bannerError,
    sessions: gate.sessions,
    safeguards: gate.safeguards,
    approvals: gate.approvals,
    events: gate.events,
  });

  async function handleReset() {
    const ok = await gate.resetGateway();
    if (ok) {
      setChatResetKey((n) => n + 1);
    }
  }

  return (
    <div className="mw-shell">
      <SiteHeader connection={gate.connection} resetting={gate.resetting} onReset={() => void handleReset()} />

      <MascotStrip
        mascot={mascot}
        connection={gate.connection}
        events={gate.events}
        approvals={gate.approvals}
      />

      <main className="mw-workspace">
        <Chat
          key={chatResetKey}
          model={model}
          chatSession={chatSession}
          connection={gate.connection}
          freezeEvent={freezeEvent}
        />
        <GatePanel gate={gate} />
      </main>

      <footer className="flex items-center justify-between gap-2 px-4 py-1 text-[10px] text-mw-muted">
        <span>Meowwall · Your agents. Your rules.</span>
        <span className="font-mono">
          {gate.connection === "online" ? "Live MCP gateway · /api/gate/*" : "Gateway disconnected"}
        </span>
      </footer>
    </div>
  );
}
