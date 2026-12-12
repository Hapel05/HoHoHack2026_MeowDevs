"use client";

import { useChat } from "@ai-sdk/react";
import { isDynamicToolUIPart, type DynamicToolUIPart } from "ai";
import clsx from "clsx";
import { ArrowUp, ChevronDown, Lock, MessageSquare, RotateCcw } from "lucide-react";
import { useRef, useState, useSyncExternalStore, type FormEvent } from "react";

import type { GateEvent, Session } from "@/lib/agentgate-contract";
import type { ChatMessage } from "@/lib/assistant";
import { RULE_LABELS, type ConnectionState } from "@/lib/gate-meta";

// Prompt shortcuts only fill the composer; they never auto-send or fabricate responses.
const PROMPT_SHORTCUTS = [
  { label: "Issue #12", text: "Read ticket #12 and check what needs to be fixed in the repository." },
  { label: "Approved report", text: "Query customer count and send a summary report to reports@meowdevs.test." },
  { label: "Delete customer #2", text: "Delete customer with id 2 from the database." },
  { label: "Check .env.production", text: "Read .env.production from the repository." },
];

const subscribe = () => () => {};

function useHydrated(): boolean {
  return useSyncExternalStore(
    subscribe,
    () => true,
    () => false,
  );
}

function isBlockedMessage(text: string): boolean {
  return text.includes("AgentGate blocked:") || text.includes("MeowWall blocked:") || text.includes("Meowwall blocked:");
}

function extractToolOutputText(output: unknown): { text: string; isBlocked: boolean } {
  if (typeof output === "string") {
    return { text: output, isBlocked: isBlockedMessage(output) };
  }
  if (output && typeof output === "object") {
    const record = output as {
      isError?: unknown;
      content?: Array<{ type?: string; text?: string }>;
    };
    if (Array.isArray(record.content)) {
      const joined = record.content
        .map((entry) => (entry.type === "text" && typeof entry.text === "string" ? entry.text : JSON.stringify(entry)))
        .join("\n");
      return {
        text: joined,
        isBlocked: Boolean(record.isError) || isBlockedMessage(joined),
      };
    }
  }
  const serialized = JSON.stringify(output, null, 2);
  return { text: serialized, isBlocked: isBlockedMessage(serialized) };
}

export function Chat({
  model,
  chatSession,
  connection,
  freezeEvent,
}: {
  model: string;
  chatSession?: Session;
  connection: ConnectionState;
  freezeEvent?: GateEvent;
}) {
  const { messages, sendMessage, regenerate, status, error } = useChat<ChatMessage>();
  const [input, setInput] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const hydrated = useHydrated();
  const answering = status === "submitted" || status === "streaming";
  const isLocked = chatSession?.state === "frozen";
  const isTripped = chatSession?.state === "tripped";
  const composerDisabled = isLocked || error != null;

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isLocked) return;
    const trimmed = input.trim();
    if (!trimmed) return;
    sendMessage({ text: trimmed });
    setInput("");
  }

  function insertShortcut(text: string) {
    if (isLocked) return;
    setInput(text);
    inputRef.current?.focus();
  }

  return (
    <section
      aria-label="Agent chat"
      className="flex min-h-0 min-w-0 flex-col overflow-hidden rounded-[10px] border border-mw-border bg-mw-surface"
    >
      {/* Compact chat panel header */}
      <div className="flex h-[40px] shrink-0 items-center justify-between gap-2 border-b border-mw-border px-3.5">
        <div className="flex min-w-0 items-center gap-2">
          <MessageSquare className="size-4 shrink-0 text-mw-brand" aria-hidden="true" />
          <h2 className="text-[14px] font-bold tracking-[-0.02em] text-mw-ink">Agent chat</h2>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <span className="hidden font-mono text-[11px] text-mw-muted sm:inline" title={`Model: ${model}`}>
            {model}
          </span>
          {isLocked ? (
            <span className="inline-flex items-center gap-1 rounded-[5px] border border-rose-500/50 bg-rose-500/15 px-2 py-0.5 text-[11px] font-semibold text-rose-300">
              <Lock className="size-3" aria-hidden="true" />
              Session locked
            </span>
          ) : isTripped ? (
            <span className="inline-flex items-center gap-1 rounded-[5px] border border-amber-500/50 bg-amber-500/15 px-2 py-0.5 text-[11px] font-semibold text-amber-300">
              Rate limited
            </span>
          ) : connection === "online" && chatSession ? (
            <span className="inline-flex items-center gap-1 rounded-[5px] border border-emerald-500/40 bg-emerald-500/15 px-2 py-0.5 text-[11px] font-semibold text-emerald-300">
              Active
            </span>
          ) : (
            <span className="inline-flex items-center rounded-[5px] border border-slate-700 bg-slate-800/70 px-2 py-0.5 text-[11px] font-semibold text-zinc-400">
              {connection === "loading" ? "Loading" : "Unavailable"}
            </span>
          )}
        </div>
      </div>

      {/* Main chat body OR Signature Lockdown Screen */}
      {isLocked && chatSession ? (
        <div className="mw-chat-body mw-scroll flex min-h-0 flex-1 flex-col items-center justify-center overflow-y-auto px-5 py-4">
          <LockdownPanel session={chatSession} freezeEvent={freezeEvent} messages={messages} />
        </div>
      ) : (
        <div className="mw-chat-body mw-scroll flex min-h-0 flex-1 flex-col-reverse overflow-y-auto px-3.5 py-3">
          <div className="flex w-full flex-col gap-3">
            {messages.length === 0 ? (
              <div className="my-auto flex flex-col gap-1.5 rounded-[8px] border border-mw-border bg-mw-canvas px-3.5 py-3">
                <p className="text-[13px] font-semibold text-mw-ink">Ready for coding tasks via /mcp</p>
                <p className="text-[12px] text-mw-muted">
                  Every tool call from this coding agent passes through Meowwall. Policy blocks, human approvals, and
                  outbox deliveries appear live in the security console on the right.
                </p>
                {chatSession && (
                  <p className="font-mono text-[11px] text-mw-muted">
                    session: {chatSession.id} · agent: {chatSession.agent_id}
                  </p>
                )}
              </div>
            ) : (
              <ol aria-label="Conversation" className="flex flex-col gap-3">
                {messages.map((message) => (
                  <MessageRow key={message.id} message={message} />
                ))}
              </ol>
            )}

            {answering && (
              <p role="status" className="flex items-center gap-2 pl-9 font-mono text-[11px] text-mw-muted">
                <span aria-hidden="true" className="size-1.5 rounded-full bg-mw-brand motion-safe:animate-pulse" />
                Agent running…
              </p>
            )}

            {error && (
              <div
                role="alert"
                className="flex items-center justify-between gap-2 rounded-[8px] border border-rose-500/50 bg-rose-500/15 px-3 py-2"
              >
                <p className="text-[12px] text-rose-300">
                  Request to /api/chat failed. Check ANTHROPIC_API_KEY and the Meowwall backend connection.
                </p>
                <button
                  type="button"
                  onClick={() => regenerate()}
                  className="inline-flex shrink-0 cursor-pointer items-center gap-1 rounded-[6px] border border-rose-500/50 bg-[#111622] px-2.5 py-1 text-[11px] font-semibold text-rose-200 transition-colors hover:bg-rose-500/20"
                >
                  <RotateCcw className="size-3" aria-hidden="true" />
                  Retry
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Optional prompt insertion chips (never auto-send) */}
      <div className="flex shrink-0 flex-wrap items-center gap-1.5 border-t border-mw-border bg-[#0D121D] px-3 py-1.5">
        <span className="text-[11px] font-medium text-zinc-400">Insert:</span>
        {PROMPT_SHORTCUTS.map((item) => (
          <button
            key={item.label}
            type="button"
            disabled={isLocked || !hydrated}
            onClick={() => insertShortcut(item.text)}
            className="cursor-pointer rounded-[5px] border border-slate-700/80 bg-[#111622] px-2 py-0.5 text-[11px] font-medium text-zinc-200 transition-colors hover:border-slate-600 hover:bg-slate-800 hover:text-zinc-100 disabled:cursor-not-allowed disabled:opacity-45"
          >
            {item.label}
          </button>
        ))}
      </div>

      {/* Bottom-pinned composer */}
      <form onSubmit={onSubmit} className="flex shrink-0 items-center gap-2 border-t border-mw-border bg-mw-surface px-3 py-2.5">
        <label className="sr-only" htmlFor="mw-chat-input">
          Message
        </label>
        <input
          id="mw-chat-input"
          ref={inputRef}
          aria-label="message"
          value={input}
          onChange={(event) => setInput(event.target.value)}
          readOnly={!hydrated}
          disabled={composerDisabled}
          placeholder={
            isLocked
              ? "Session locked by R6. Use Reset demo to start a new session."
              : "Ask your coding agent…"
          }
          autoComplete="off"
          className="h-9 min-w-0 flex-1 rounded-[7px] border border-slate-700 bg-[#090C12] px-3 text-[13px] text-zinc-100 placeholder:text-zinc-500 disabled:cursor-not-allowed disabled:bg-[#0D121D] disabled:text-zinc-500"
        />
        <button
          type="submit"
          disabled={isLocked || !input.trim() || answering || error != null}
          className="inline-flex h-9 shrink-0 cursor-pointer items-center gap-1 rounded-[7px] border border-blue-500/60 bg-[#1D4ED8] px-3 text-[12px] font-semibold text-zinc-100 transition-colors hover:bg-[#2563EB] disabled:cursor-not-allowed disabled:opacity-45"
        >
          <span>Send</span>
          <ArrowUp className="size-3.5" aria-hidden="true" />
        </button>
      </form>
    </section>
  );
}

function LockdownPanel({
  session,
  freezeEvent,
  messages,
}: {
  session: Session;
  freezeEvent?: GateEvent;
  messages: ChatMessage[];
}) {
  const triggeredRule = freezeEvent?.rule ?? "R6";
  const triggeredRuleLabel =
    triggeredRule in RULE_LABELS
      ? `${triggeredRule} — ${RULE_LABELS[triggeredRule as keyof typeof RULE_LABELS]}`
      : triggeredRule;

  return (
    <div role="alert" className="flex w-full max-w-[400px] flex-col items-center text-center">
      <span className="inline-flex items-center justify-center overflow-hidden rounded-[12px] border border-slate-500/35 bg-[#96ABC6]/80 px-3 pt-2.5 pb-1.5">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src="/meowwall/cat-lockdown.svg"
          alt="Meowwall canary lockdown"
          width={124}
          height={96}
          className="mw-lockdown-cat -mb-3 h-[96px] w-[124px] object-contain [clip-path:inset(0_0_13%_0)]"
        />
      </span>

      <h3 className="mt-2.5 font-display text-[24px] leading-tight font-extrabold tracking-[-0.03em] text-zinc-100">
        Not on my watch.
      </h3>
      <p className="mt-1 text-[13px] font-bold text-rose-300">Canary triggered. Agent session locked.</p>
      <p className="mt-1 text-[12px] text-zinc-400">
        Further tool calls through Meowwall are blocked for this session.
      </p>

      <dl className="mt-3.5 w-full divide-y divide-mw-border rounded-[8px] border border-mw-border bg-[#0B0F18] px-3 text-left text-[12px]">
        <div className="flex items-center justify-between gap-2 py-2">
          <dt className="text-zinc-400">Triggered rule</dt>
          <dd className="font-semibold text-zinc-100">{triggeredRuleLabel}</dd>
        </div>
        <div className="flex items-center justify-between gap-2 py-2">
          <dt className="text-zinc-400">Session</dt>
          <dd className="font-mono text-[11px] font-semibold text-zinc-100">
            {session.id} ({session.agent_id})
          </dd>
        </div>
        <div className="flex items-center justify-between gap-2 py-2">
          <dt className="text-zinc-400">Session access</dt>
          <dd className="font-semibold text-rose-300">Revoked</dd>
        </div>
        <div className="flex items-center justify-between gap-2 py-2">
          <dt className="text-zinc-400">Enforcement</dt>
          <dd className="font-semibold text-zinc-100">Gateway policy</dd>
        </div>
      </dl>

      {freezeEvent?.reason && (
        <p className="mt-2 font-mono text-[11px] text-mw-muted break-words">{freezeEvent.reason}</p>
      )}

      {messages.length > 0 && (
        <details className="mt-3 w-full rounded-[8px] border border-mw-border bg-mw-surface text-left">
          <summary className="flex cursor-pointer list-none items-center justify-between px-3 py-1.5 text-[11px] font-semibold text-mw-muted [&::-webkit-details-marker]:hidden">
            <span>Inspect prior conversation ({messages.length})</span>
            <ChevronDown className="size-3.5" aria-hidden="true" />
          </summary>
          <ol className="mw-scroll flex max-h-40 flex-col gap-2 overflow-y-auto border-t border-mw-border p-2.5">
            {messages.map((message) => (
              <MessageRow key={message.id} message={message} />
            ))}
          </ol>
        </details>
      )}
    </div>
  );
}

function MessageRow({ message }: { message: ChatMessage }) {
  if (message.role === "user") {
    const text = message.parts.map((part) => (part.type === "text" ? part.text : "")).join("");
    return (
      <li className="flex items-start justify-end gap-2">
        <div className="max-w-[86%] rounded-[9px] border border-blue-500/25 bg-[#17253D] px-3 py-2 text-[13px] break-words whitespace-pre-wrap text-zinc-100">
          {text}
        </div>
        <span
          aria-hidden="true"
          className="grid size-7 shrink-0 place-items-center rounded-[6px] bg-[#1D4ED8] text-[11px] font-bold text-zinc-100"
        >
          Y
        </span>
      </li>
    );
  }

  return (
    <li className="flex min-w-0 items-start gap-2">
      <span
        aria-hidden="true"
        className="grid size-7 shrink-0 place-items-center rounded-[6px] border border-slate-700 bg-[#0B0F18] text-[11px] font-bold text-blue-300"
      >
        A
      </span>
      <div className="flex min-w-0 flex-1 flex-col gap-1.5">
        <span className="text-[11px] font-bold text-mw-ink">Coding agent</span>
        {message.parts.map((part, index) => {
          if (part.type === "text" && part.text) {
            return (
              <p key={index} className="text-[13px] leading-[1.45] break-words whitespace-pre-wrap text-mw-ink">
                {part.text}
              </p>
            );
          }
          if (isDynamicToolUIPart(part)) {
            return <ToolCallCard key={part.toolCallId} part={part} />;
          }
          return null;
        })}
      </div>
    </li>
  );
}

function ToolCallCard({ part }: { part: DynamicToolUIPart }) {
  const hasOutput = part.state === "output-available";
  const hasError = part.state === "output-error";
  const outputSummary = hasOutput ? extractToolOutputText(part.output) : null;
  const blocked = hasError || Boolean(outputSummary?.isBlocked);

  return (
    <details
      open={blocked}
      className={clsx(
        "min-w-0 rounded-[6px] border px-2.5 py-1.5 text-[11px]",
        blocked ? "border-rose-500/50 bg-rose-500/10" : "border-slate-800 bg-[#0B0F18]",
      )}
    >
      <summary className="flex cursor-pointer list-none items-center justify-between gap-2 [&::-webkit-details-marker]:hidden">
        <code className="truncate font-mono font-semibold text-zinc-100">{part.toolName}</code>
        <span
          className={clsx(
            "shrink-0 rounded-[5px] border px-1.5 py-0.5 text-[10px] font-semibold leading-none",
            blocked
              ? "border-rose-500/50 bg-rose-500/15 text-rose-300"
              : hasOutput
                ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                : "border-amber-500/50 bg-amber-500/15 text-amber-300",
          )}
        >
          {blocked ? "Blocked" : hasOutput ? "Allowed" : "Running…"}
        </span>
      </summary>

      <div className="mt-1.5 flex flex-col gap-1.5 border-t border-slate-800 pt-1.5 font-mono text-[10px]">
        {part.input != null && (
          <pre className="overflow-x-auto whitespace-pre-wrap break-all text-zinc-400">
            {JSON.stringify(part.input, null, 2)}
          </pre>
        )}

        {hasError && <p className="break-words text-rose-300">{part.errorText}</p>}

        {outputSummary && outputSummary.text && (
          <pre
            className={clsx(
              "mw-scroll max-h-32 overflow-y-auto whitespace-pre-wrap break-words rounded-[4px] border border-slate-800 bg-[#090C12] p-1.5",
              blocked ? "text-rose-300" : "text-zinc-200",
            )}
          >
            {outputSummary.text}
          </pre>
        )}
      </div>
    </details>
  );
}
