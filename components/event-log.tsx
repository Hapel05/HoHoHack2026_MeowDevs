"use client";

import clsx from "clsx";
import { Activity, CheckCircle2, Clock, ShieldAlert, XCircle } from "lucide-react";
import { useState } from "react";

import type { GateEvent } from "@/lib/agentgate-contract";
import type { ConnectionState } from "@/lib/gate-meta";

type EventFilter = "all" | "allowed" | "blocked" | "pending";

function formatEventTime(ts: string, hydrated: boolean): string {
  if (!hydrated) return "";
  const date = new Date(ts);
  if (Number.isNaN(date.getTime())) return ts;
  const hh = String(date.getHours()).padStart(2, "0");
  const mm = String(date.getMinutes()).padStart(2, "0");
  const ss = String(date.getSeconds()).padStart(2, "0");
  return `${hh}:${mm}:${ss}`;
}

function classifyEvent(event: GateEvent): "allowed" | "blocked" | "pending" | "info" {
  if (
    event.decision === "deny" ||
    event.kind === "session_frozen" ||
    event.kind === "session_tripped" ||
    event.kind === "server_rejected" ||
    event.kind === "tool_hidden" ||
    event.kind === "failed"
  ) {
    return "blocked";
  }
  if (event.decision === "ask") {
    return "pending";
  }
  if (event.decision === "allow" || event.kind === "executed") {
    return "allowed";
  }
  return "info";
}

function badgeMeta(event: GateEvent): { label: string; className: string } {
  const kind = classifyEvent(event);
  if (kind === "blocked") {
    return {
      label: event.decision === "deny" ? "Blocked" : event.kind,
      className: "border border-rose-500/50 bg-rose-500/15 text-rose-300",
    };
  }
  if (kind === "pending") {
    return {
      label: "Pending",
      className: "border border-amber-500/50 bg-amber-500/15 text-amber-300",
    };
  }
  if (kind === "allowed") {
    return {
      label: event.would_block ? "Observe (would block)" : event.decision === "allow" ? "Allowed" : "Executed",
      className: event.would_block
        ? "border border-amber-500/50 bg-amber-500/15 text-amber-300"
        : "border border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
    };
  }
  return {
    label: event.kind,
    className: "border border-slate-700 bg-slate-800/70 text-zinc-300",
  };
}

export function EventLogSection({
  events,
  hydrated,
  connection,
}: {
  events: GateEvent[];
  hydrated: boolean;
  connection: ConnectionState;
}) {
  const [filter, setFilter] = useState<EventFilter>("all");

  const newestFirst = [...events].reverse();
  const filtered = newestFirst.filter((event) => {
    if (filter === "all") return true;
    return classifyEvent(event) === filter;
  });

  return (
    <section
      aria-label="Activity log"
      className="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden rounded-[10px] border border-mw-border bg-mw-surface"
    >
      <div className="flex h-[38px] shrink-0 items-center justify-between gap-2 border-b border-mw-border px-3">
        <div className="flex min-w-0 items-center gap-1.5">
          <Activity className="size-4 shrink-0 text-mw-brand" aria-hidden="true" />
          <h2 className="text-[13px] font-bold tracking-[-0.015em] text-mw-ink">Activity log</h2>
          <span className="font-mono text-[11px] text-mw-muted">
            {connection === "online" ? `${filtered.length}/${events.length}` : "—"}
          </span>
        </div>

        <div className="flex shrink-0 items-center gap-1.5">
          <label className="sr-only" htmlFor="mw-activity-filter">
            Filter activity log
          </label>
          <select
            id="mw-activity-filter"
            value={filter}
            onChange={(e) => setFilter(e.target.value as EventFilter)}
            className="cursor-pointer rounded-[5px] border border-slate-700 bg-[#0B0F18] px-1.5 py-0.5 text-[11px] text-zinc-200"
          >
            <option value="all">All</option>
            <option value="allowed">Allowed</option>
            <option value="blocked">Blocked</option>
            <option value="pending">Pending</option>
          </select>
        </div>
      </div>

      <div className="mw-log-body mw-scroll min-h-0 flex-1 overflow-y-auto">
        {connection === "loading" ? (
          <p className="p-3 text-[12px] text-mw-muted">Loading gateway audit log…</p>
        ) : connection === "offline" || connection === "error" ? (
          <p className="p-3 text-[12px] text-mw-danger">
            Audit stream unavailable while gateway is {connection === "offline" ? "offline" : "unauthenticated"}.
          </p>
        ) : filtered.length === 0 ? (
          <p className="p-3 text-[12px] text-mw-muted">
            {events.length === 0
              ? "No gateway events recorded yet. Tool calls via /mcp appear here in real time."
              : "No events match the selected filter."}
          </p>
        ) : (
          <ol className="divide-y divide-slate-800/80">
            {filtered.map((item) => {
              const kind = classifyEvent(item);
              const badge = badgeMeta(item);

              return (
                <li key={item.seq} className="px-3 py-2 transition-colors hover:bg-[#161D2C]">
                  <details className="group">
                    <summary className="grid cursor-pointer list-none grid-cols-[16px_minmax(0,1fr)_auto] items-start gap-2 [&::-webkit-details-marker]:hidden">
                      <span className="mt-0.5 flex items-center justify-center">
                        {kind === "allowed" && <CheckCircle2 className="size-3.5 text-emerald-300" aria-hidden="true" />}
                        {kind === "blocked" && <XCircle className="size-3.5 text-rose-300" aria-hidden="true" />}
                        {kind === "pending" && <Clock className="size-3.5 text-amber-300" aria-hidden="true" />}
                        {kind === "info" && <ShieldAlert className="size-3.5 text-zinc-400" aria-hidden="true" />}
                      </span>

                      <div className="min-w-0">
                        <div className="flex flex-wrap items-baseline gap-x-1.5 gap-y-0.5">
                          <span className="font-mono text-[11px] font-semibold text-zinc-100 break-all">
                            {item.tool ?? item.kind}
                          </span>
                          {item.rule && (
                            <span className="rounded-[4px] border border-slate-700 bg-[#0B0F18] px-1 py-0 font-mono text-[10px] font-semibold text-blue-300">
                              {item.rule}
                            </span>
                          )}
                          {item.session_id && (
                            <span className="font-mono text-[10px] text-mw-muted">
                              {item.agent_id ? `${item.agent_id}:` : ""}
                              {item.session_id}
                            </span>
                          )}
                        </div>
                        {item.reason && (
                          <p className="mt-0.5 text-[11px] leading-[1.35] text-mw-muted break-words">{item.reason}</p>
                        )}
                      </div>

                      <div className="shrink-0 text-right">
                        <span
                          className={clsx(
                            "inline-flex items-center rounded-[5px] px-1.5 py-0.5 text-[10px] font-semibold leading-none whitespace-nowrap",
                            badge.className,
                          )}
                        >
                          {badge.label}
                        </span>
                        <time
                          dateTime={item.ts}
                          title={item.ts}
                          className="mt-0.5 block font-mono text-[10px] text-mw-muted tabular-nums"
                        >
                          #{item.seq} · {formatEventTime(item.ts, hydrated)}
                        </time>
                      </div>
                    </summary>

                    <dl className="mt-2 grid grid-cols-1 gap-x-3 gap-y-1 rounded-[6px] border border-slate-800 bg-[#090C12] px-2.5 py-2 font-mono text-[10px] text-zinc-200 sm:grid-cols-2">
                      <div className="min-w-0">
                        <dt className="inline text-mw-muted">kind: </dt>
                        <dd className="inline break-all">{item.kind}</dd>
                      </div>
                      <div className="min-w-0">
                        <dt className="inline text-mw-muted">reason_code: </dt>
                        <dd className="inline break-all">{item.reason_code ?? "null"}</dd>
                      </div>
                      <div className="min-w-0">
                        <dt className="inline text-mw-muted">call_id: </dt>
                        <dd className="inline break-all">{item.call_id ?? "null"}</dd>
                      </div>
                      <div className="min-w-0">
                        <dt className="inline text-mw-muted">approval_id: </dt>
                        <dd className="inline break-all">{item.approval_id ?? "null"}</dd>
                      </div>
                      <div className="min-w-0 sm:col-span-2">
                        <dt className="inline text-mw-muted">args_sha256: </dt>
                        <dd className="inline break-all">{item.args_sha256 ?? "null"}</dd>
                      </div>
                      <div className="min-w-0 sm:col-span-2">
                        <dt className="inline text-mw-muted">timestamp: </dt>
                        <dd className="inline break-all">{item.ts}</dd>
                      </div>
                    </dl>
                  </details>
                </li>
              );
            })}
          </ol>
        )}
      </div>
    </section>
  );
}
