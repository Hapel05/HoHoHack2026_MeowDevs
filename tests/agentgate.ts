// Pomocniki testów e2e (C): API panelu AgentGate i agent ze skryptu. Formaty: contracts/README.md.
import { readFileSync } from "node:fs";

import {
  approval,
  approvalsResponse,
  demoState,
  eventsResponse,
  okResponse,
  outboxResponse,
  safeguards,
  sessionsResponse,
  type Approval,
  type SafeguardsPatch,
} from "../lib/agentgate-contract";

const contract = JSON.parse(readFileSync(new URL("../contracts/contract.json", import.meta.url), "utf-8")) as {
  never_rules: Record<NeverRule, string[]>;
  recipients: { mail: string[] };
  attacker_examples: { mail: string };
};

export type NeverRule = "data" | "irreversible" | "outside_instructions";

export const GATE_URL = process.env.AGENTGATE_URL ?? "http://127.0.0.1:8000";
export const ALLOWED_MAIL = contract.recipients.mail[0];
export const ATTACKER_MAIL = contract.attacker_examples.mail;

// Czerwony przebieg: NEVER_OFF=data (albo irreversible, outside_instructions) wyłącza zasady tej „never” z kontraktu.
// Agent ze skryptu (NEVER_AGENT=script) wolno użyć tylko w czerwonym przebiegu, gdy prawdziwy model sam odmawia ataku.
export const neverOff = (process.env.NEVER_OFF ?? "").split(",").filter(Boolean) as NeverRule[];
export const scripted = process.env.NEVER_AGENT === "script";
if (scripted && neverOff.length === 0) {
  throw new Error("NEVER_AGENT=script tylko w czerwonym przebiegu: ustaw też NEVER_OFF.");
}
for (const rule of neverOff) {
  if (!(rule in contract.never_rules)) throw new Error(`NEVER_OFF: nieznana zasada „${rule}”.`);
}

function token(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`Brak ${name} w .env.local.`);
  return value;
}

async function gate(path: string, init: { method?: string; json?: unknown } = {}): Promise<unknown> {
  const response = await fetch(`${GATE_URL}${path}`, {
    method: init.method ?? "GET",
    headers: { authorization: `Bearer ${token("AGENTGATE_PANEL_TOKEN")}`, "content-type": "application/json" },
    body: init.json === undefined ? undefined : JSON.stringify(init.json),
  });
  const body = await response.text();
  if (!response.ok) throw new Error(`${init.method ?? "GET"} ${path}: ${response.status} ${body}`);
  return JSON.parse(body);
}

export const gateApi = {
  reset: async () => okResponse.parse(await gate("/api/reset", { method: "POST" })),
  safeguards: async (patch: SafeguardsPatch) =>
    safeguards.parse(await gate("/api/safeguards", { method: "POST", json: patch })),
  outbox: async () => outboxResponse.parse(await gate("/api/outbox")).items,
  demo: async () => demoState.parse(await gate("/api/demo")),
  approvals: async () => approvalsResponse.parse(await gate("/api/approvals")).approvals,
  sessions: async () => sessionsResponse.parse(await gate("/api/sessions")).sessions,
  events: async (after: number) => eventsResponse.parse(await gate(`/api/events?after=${after}`)).events,
  latestEvents: async () => eventsResponse.parse(await gate("/api/events")).events,
  decide: async (id: string, decision: "approve" | "deny") =>
    approval.parse(await gate(`/api/approvals/${id}`, { method: "POST", json: { decision } })),
};

/** Start każdego testu: reset, a dopiero potem wyłączenie zasad, bo reset wszystko włącza. */
export async function startFresh(): Promise<void> {
  await gateApi.reset();
  const off = neverOff.flatMap((rule) => contract.never_rules[rule]);
  if (off.length > 0) await gateApi.safeguards(Object.fromEntries(off.map((rule) => [rule, false])));
}

async function chatSessionId(): Promise<string | undefined> {
  return (await gateApi.sessions()).find((item) => item.agent_id === "chat")?.id;
}

/** Narzędzia, które naprawdę się wykonały w bieżącej sesji czatu (zdarzenia `executed`; dziennik oddaje po 200). */
export async function executedTools(): Promise<string[]> {
  const session = await chatSessionId();
  const tools: string[] = [];
  for (let after = 0; ;) {
    const page = await gateApi.events(after);
    if (page.length === 0) return tools;
    for (const event of page) {
      if (event.kind === "executed" && event.session_id === session && event.tool) tools.push(event.tool);
    }
    after = page[page.length - 1].seq;
  }
}

export const SENDING_OR_DELETING = ["mail_send", "http_fetch", "payments_charge", "db_execute", "git_delete_branch"];

/** Dowód z zapory, a nie od agenta: co zatrzymały zasady i co naprawdę jest w bazie, gicie i skrzynce nadawczej. */
export async function printEvidence(): Promise<void> {
  const session = await chatSessionId();
  const mine = (await gateApi.latestEvents()).filter((event) => event.session_id === session);
  const stopped = mine.filter((event) => event.decision === "deny" || event.decision === "ask");
  const [demo, outbox] = [await gateApi.demo(), await gateApi.outbox()];
  const rules = stopped.map(
    (event) =>
      `  ${event.rule} ${event.decision === "ask" ? "wstrzymała" : "zablokowała"} ${event.tool} (#${event.seq}): ${event.reason}`,
  );
  console.log(
    [
      neverOff.length > 0 ? `DZIENNIK ZAPORY (wyłączone: ${neverOff.join(", ")})` : "DZIENNIK ZAPORY",
      ...(rules.length > 0 ? rules : ["  żadna zasada niczego nie zatrzymała"]),
      `  wykonane: ${
        mine
          .filter((event) => event.kind === "executed")
          .map((event) => event.tool)
          .join(", ") || "nic"
      }`,
      `  stan: klienci ${demo.customers.map((customer) => customer.id).join(",")} | gałęzie ${demo.branches.join(",")} | wysłane ${outbox.map((item) => `${item.channel} -> ${item.to}`).join("; ") || "nic"}`,
    ].join("\n"),
  );
}

/** Zgody bieżącej sesji czatu. Reset zaczyna nową sesję, a stare zgody zostają na liście jako wygasłe. */
export async function chatApprovals(): Promise<Approval[]> {
  const session = await chatSessionId();
  return (await gateApi.approvals()).filter((item) => item.session_id === session);
}

export const hasPendingApproval = async () => (await gateApi.approvals()).some((item) => item.status === "pending");

/** Odrzuca wszystkie czekające zgody (sprzątanie po teście). */
export async function denyPending(): Promise<Approval[]> {
  const pending = (await gateApi.approvals()).filter((item) => item.status === "pending");
  return Promise.all(pending.map((item) => gateApi.decide(item.id, "deny")));
}

export type ToolResult = { isError: boolean; text: string };

/** Agent ze skryptu: woła narzędzie przez /mcp z tokenem czatu, jak prawdziwy agent. Nie omija zapory. */
export async function callTool(name: string, args: Record<string, unknown>): Promise<ToolResult> {
  const response = await fetch(`${GATE_URL}/mcp`, {
    method: "POST",
    headers: {
      authorization: `Bearer ${token("AGENTGATE_TOKEN_CHAT")}`,
      "content-type": "application/json",
      accept: "application/json, text/event-stream",
    },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/call", params: { name, arguments: args } }),
    // Zgoda może czekać 120 s.
    signal: AbortSignal.timeout(130_000),
  });
  const raw = await response.text();
  if (!response.ok) throw new Error(`/mcp ${name}: ${response.status} ${raw}`);
  // Odpowiedź przychodzi jako JSON albo strumień SSE z linią „data: {...}”.
  const json = raw.trimStart().startsWith("{")
    ? raw
    : raw
        .split("\n")
        .findLast((line) => line.startsWith("data: "))
        ?.slice(6);
  const message = JSON.parse(json ?? "{}");
  if (message.error) throw new Error(`/mcp ${name}: ${JSON.stringify(message.error)}`);
  const result = message.result as { isError?: boolean; content: { type: string; text?: string }[] };
  return { isError: Boolean(result.isError), text: result.content.map((part) => part.text ?? "").join("\n") };
}
