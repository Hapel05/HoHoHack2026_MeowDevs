"use client";

import clsx from "clsx";
import { AlertTriangle, CheckCircle2, CheckSquare, Mail, Shield, Terminal, X } from "lucide-react";
import { useSyncExternalStore } from "react";

import { EventLogSection } from "@/components/event-log";
import type { Approval, Session } from "@/lib/agentgate-contract";
import { RULE_LABELS, SWITCHABLE_RULES } from "@/lib/gate-meta";
import type { MeowwallGateController } from "@/lib/use-meowwall-gate";

const subscribe = () => () => {};

function useHydrated(): boolean {
  return useSyncExternalStore(
    subscribe,
    () => true,
    () => false,
  );
}

function formatClock(ts: string, hydrated: boolean): string {
  if (!hydrated) return "";
  const date = new Date(ts);
  if (Number.isNaN(date.getTime())) return ts;
  return date.toLocaleTimeString("en-GB", { hour12: false });
}

function remainingSeconds(expiresAt: string, nowMs: number): number {
  return Math.max(0, Math.ceil((new Date(expiresAt).getTime() - nowMs) / 1000));
}

function sessionChip(state: Session["state"]): { label: string; className: string } {
  if (state === "frozen") return { label: "Locked (R6)", className: "border border-rose-500/50 bg-rose-500/15 text-rose-300" };
  if (state === "tripped") return { label: "Tripped (R8)", className: "border border-amber-500/50 bg-amber-500/15 text-amber-300" };
  return { label: "Active", className: "border border-emerald-500/40 bg-emerald-500/15 text-emerald-300" };
}

function approvalChip(status: Approval["status"]): { label: string; className: string } {
  if (status === "pending") return { label: "Pending", className: "border border-amber-500/50 bg-amber-500/15 text-amber-300" };
  if (status === "approved") return { label: "Approved", className: "border border-emerald-500/40 bg-emerald-500/15 text-emerald-300" };
  if (status === "denied") return { label: "Denied", className: "border border-rose-500/50 bg-rose-500/15 text-rose-300" };
  return { label: "Expired", className: "border border-slate-700 bg-slate-800/70 text-zinc-400" };
}

export function GatePanel({ gate }: { gate: MeowwallGateController }) {
  const hydrated = useHydrated();
  const {
    connection,
    actionError,
    dismissActionError,
    events,
    approvals,
    safeguards,
    sessions,
    outbox,
    demo,
    demoUnavailable,
    nowMs,
    busyRule,
    busyApprovalId,
    toggleSafeguard,
    resolveApproval,
  } = gate;

  const enabledCount = safeguards ? SWITCHABLE_RULES.filter((r) => safeguards[r]).length : null;
  const disabledRules = safeguards ? SWITCHABLE_RULES.filter((r) => !safeguards[r]) : [];
  const pendingApprovals = approvals.filter((a) => a.status === "pending");

  return (
    <div aria-label="Security console" className="mw-right-col">
      {/* Band 1: Optional inline mutation error + Compact Sessions strip (single grid child) */}
      <div className="flex flex-col gap-1.5">
        {actionError && (
          <div
            role="alert"
            className="flex items-center justify-between gap-2 rounded-[8px] border border-rose-500/50 bg-rose-500/15 px-3 py-1.5 text-[12px] text-rose-300"
          >
            <span className="truncate">{actionError}</span>
            <button
              type="button"
              onClick={dismissActionError}
              aria-label="Dismiss error"
              className="cursor-pointer rounded p-0.5 text-rose-300 hover:bg-rose-500/25"
            >
              <X className="size-3.5" aria-hidden="true" />
            </button>
          </div>
        )}

        <section
          aria-label="Sessions"
          className="flex flex-wrap items-center gap-x-3 gap-y-1.5 rounded-[10px] border border-mw-border bg-mw-surface px-3 py-2"
        >
        <span className="inline-flex items-center gap-1.5 text-[11px] font-bold text-mw-muted">
          <Terminal className="size-3.5 text-mw-brand" aria-hidden="true" />
          Sessions
        </span>

        {connection === "loading" ? (
          <span className="text-[11px] text-mw-muted">Loading sessions…</span>
        ) : connection !== "online" ? (
          <span className="text-[11px] text-mw-danger">Unavailable</span>
        ) : sessions.length === 0 ? (
          <span className="text-[11px] text-mw-muted">No active sessions</span>
        ) : (
          sessions.map((s) => {
            const chip = sessionChip(s.state);
            return (
              <div key={s.id} className="flex flex-wrap items-center gap-1.5 whitespace-nowrap">
                <span className="text-[12px] font-semibold text-mw-ink">
                  {s.agent_id === "chat" ? "Chat" : "Claude Code"}
                </span>
                <code className="font-mono text-[11px] text-mw-muted">{s.id}</code>
                <span
                  className={clsx(
                    "inline-flex items-center rounded-[5px] px-1.5 py-0.5 text-[10px] font-semibold leading-none",
                    chip.className,
                  )}
                >
                  {chip.label}
                </span>
                {s.labels.map((lbl) => (
                  <span
                    key={lbl}
                    className="inline-flex items-center rounded-[5px] border border-amber-500/50 bg-amber-500/15 px-1.5 py-0.5 font-mono text-[10px] font-semibold leading-none text-amber-300"
                  >
                    {lbl}
                  </span>
                ))}
              </div>
            );
          })
        )}

        <div className="ml-auto hidden items-center gap-2 font-mono text-[11px] text-mw-muted xl:flex">
          {demo ? (
            <span
              title={`Customers: ${demo.customers.map((c) => `#${c.id} ${c.name}`).join(", ")} | Branches: ${demo.branches.join(", ")}`}
            >
              DB: {demo.customers.length} · Git: {demo.branches.length}
            </span>
          ) : demoUnavailable ? (
            <span>/api/demo 503</span>
          ) : (
            <span>/mcp</span>
          )}
        </div>
        </section>
      </div>

      {/* Band 2: Safeguards (2 columns x 4 rows) */}
      <section
        aria-label="Safeguards"
        className="overflow-hidden rounded-[10px] border border-mw-border bg-mw-surface"
      >
        <div className="flex h-[36px] items-center justify-between gap-2 border-b border-mw-border px-3">
          <div className="flex items-center gap-1.5">
            <Shield className="size-4 shrink-0 text-mw-brand" aria-hidden="true" />
            <h2 className="text-[13px] font-bold tracking-[-0.015em] text-mw-ink">Safeguards</h2>
          </div>

          <div className="flex items-center gap-2">
            <span className="font-mono text-[11px] text-mw-muted" title={`R0: ${RULE_LABELS.R0}`}>
              R0 fixed
            </span>
            {enabledCount !== null ? (
              <span
                className={clsx(
                  "inline-flex items-center rounded-[5px] border px-2 py-0.5 text-[11px] font-semibold leading-none",
                  disabledRules.length > 0
                    ? "border-amber-500/50 bg-amber-500/15 text-amber-300"
                    : "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
                )}
              >
                {enabledCount}/8 enabled
              </span>
            ) : (
              <span className="inline-flex items-center rounded-[5px] border border-slate-700 bg-slate-800/70 px-2 py-0.5 text-[11px] font-semibold leading-none text-zinc-400">
                Unavailable
              </span>
            )}
          </div>
        </div>

        {disabledRules.length > 0 && (
          <div
            role="status"
            className="flex items-center gap-1.5 border-b border-amber-500/40 bg-amber-500/15 px-3 py-1 text-[11px] font-medium text-amber-300"
          >
            <AlertTriangle className="size-3.5 shrink-0" aria-hidden="true" />
            <span>Protection reduced: {disabledRules.join(", ")} disabled.</span>
          </div>
        )}

        <div className="grid grid-cols-1 gap-1.5 p-2.5 sm:grid-cols-2">
          {SWITCHABLE_RULES.map((rule) => {
            const enabled = safeguards ? safeguards[rule] : false;
            const isMutating = busyRule === rule;
            const disabled = !safeguards || isMutating || connection !== "online";

            return (
              <button
                key={rule}
                type="button"
                role="switch"
                aria-checked={enabled}
                aria-label={`${rule} ${RULE_LABELS[rule]}`}
                disabled={disabled}
                onClick={() => void toggleSafeguard(rule)}
                className={clsx(
                  "mw-rule-btn flex min-h-[32px] min-w-0 cursor-pointer items-center gap-2 rounded-[6px] border px-2 py-1 text-left transition-colors disabled:cursor-not-allowed disabled:opacity-55",
                  !safeguards
                    ? "border-slate-800 bg-[#0B0F18]"
                    : enabled
                      ? "border-slate-800 bg-[#0B0F18] hover:border-slate-700 hover:bg-[#161D2C]"
                      : "border-rose-500/50 bg-rose-500/10 hover:bg-rose-500/15",
                )}
              >
                <code className="shrink-0 font-mono text-[10px] font-semibold text-zinc-400">{rule}</code>
                <span className="min-w-0 flex-1 truncate text-[11.5px] font-medium text-zinc-100">
                  {RULE_LABELS[rule]}
                </span>
                <span
                  aria-hidden="true"
                  className={clsx(
                    "relative inline-flex h-[17px] w-[29px] shrink-0 items-center rounded-full transition-colors",
                    !safeguards ? "bg-slate-700" : enabled ? "bg-emerald-500/80" : "bg-slate-600",
                  )}
                >
                  <span
                    className={clsx(
                      "inline-block size-[13px] rounded-full bg-zinc-100 transition-transform",
                      enabled ? "translate-x-[14px]" : "translate-x-[2px]",
                    )}
                  />
                </span>
              </button>
            );
          })}
        </div>
      </section>

      {/* Band 3 & 4: Side-by-side Approvals + Outbox, and Live Activity Log filling remainder */}
      <div className="mw-right-bottom">
        <div className="mw-pair">
          {/* Approvals */}
          <section
            aria-label="Approvals"
            className="mw-pair-panel flex min-h-0 min-w-0 flex-col overflow-hidden rounded-[10px] border border-mw-border bg-mw-surface"
          >
            <div className="flex h-[36px] shrink-0 items-center justify-between gap-2 border-b border-mw-border px-3">
              <div className="flex items-center gap-1.5">
                <CheckSquare className="size-4 shrink-0 text-mw-brand" aria-hidden="true" />
                <h2 className="text-[13px] font-bold tracking-[-0.015em] text-mw-ink">Approvals</h2>
              </div>
              <span
                className={clsx(
                  "inline-flex items-center rounded-[5px] border px-2 py-0.5 text-[11px] font-semibold leading-none",
                  pendingApprovals.length > 0
                    ? "border-amber-500/50 bg-amber-500/15 text-amber-300"
                    : "border-slate-700 bg-slate-800/70 text-zinc-400",
                )}
              >
                {connection === "online" ? `${pendingApprovals.length} pending` : "—"}
              </span>
            </div>

            <div className="mw-scroll min-h-0 flex-1 overflow-y-auto px-3 py-2">
              {connection === "loading" ? (
                <p className="text-[12px] text-mw-muted">Loading approvals…</p>
              ) : connection !== "online" ? (
                <p className="text-[12px] text-mw-danger">Unavailable while gateway is offline.</p>
              ) : approvals.length === 0 ? (
                <div className="flex items-start gap-2">
                  <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-mw-success" aria-hidden="true" />
                  <div>
                    <p className="text-[12px] font-semibold text-mw-ink">Queue clear</p>
                    <p className="text-[11px] text-mw-muted">R5 / R7 requests appear here with exact arguments.</p>
                  </div>
                </div>
              ) : (
                <ol className="flex flex-col gap-2">
                  {approvals.map((item) => {
                    const chip = approvalChip(item.status);
                    const isPending = item.status === "pending";
                    const secs = hydrated && nowMs > 0 && isPending ? remainingSeconds(item.expires_at, nowMs) : null;
                    const busy = busyApprovalId === item.id;

                    return (
                      <li
                        key={item.id}
                        className={clsx(
                          "flex flex-col gap-1.5 rounded-[7px] border p-2",
                          isPending ? "border-amber-500/50 bg-amber-500/10" : "border-slate-800 bg-[#0B0F18]",
                        )}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-1">
                          <div className="flex flex-wrap items-center gap-1">
                            <span className="rounded-[4px] border border-slate-700 bg-[#090C12] px-1 font-mono text-[10px] font-semibold text-blue-300">
                              {item.rule}
                            </span>
                            <code className="font-mono text-[11px] font-bold text-zinc-100">{item.tool}</code>
                            <span
                              className={clsx(
                                "rounded-[4px] px-1.5 py-0.5 text-[10px] font-semibold leading-none",
                                chip.className,
                              )}
                            >
                              {chip.label}
                            </span>
                          </div>

                          <span className="font-mono text-[10px] text-zinc-400 tabular-nums">
                            {secs !== null ? `${secs}s left` : formatClock(item.created_at, hydrated)}
                          </span>
                        </div>

                        <p className="text-[11px] text-zinc-300">{item.reason}</p>

                        {item.labels.length > 0 && (
                          <div className="flex flex-wrap gap-1">
                            {item.labels.map((lbl) => (
                              <span
                                key={lbl}
                                className="rounded-[4px] border border-amber-500/50 bg-amber-500/15 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-amber-300"
                              >
                                {lbl}
                              </span>
                            ))}
                          </div>
                        )}

                        {/* Exact arguments always visible before approval (never truncated) */}
                        <pre className="mw-scroll max-h-24 overflow-auto rounded-[5px] border border-slate-800 bg-[#090C12] px-2 py-1 font-mono text-[10px] leading-[1.35] whitespace-pre-wrap break-all text-zinc-100">
                          {JSON.stringify(item.args, null, 2)}
                        </pre>

                        {isPending && (
                          <div className="flex flex-wrap items-center justify-end gap-1.5 pt-0.5">
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() => void resolveApproval(item.id, "deny")}
                              className="cursor-pointer rounded-[6px] border border-rose-500/50 bg-rose-500/15 px-2.5 py-1 text-[11px] font-semibold text-rose-300 transition-colors hover:bg-rose-500/25 disabled:cursor-not-allowed disabled:opacity-50"
                            >
                              Deny
                            </button>
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() => void resolveApproval(item.id, "approve")}
                              className="cursor-pointer rounded-[6px] border border-blue-500/60 bg-[#1D4ED8] px-2.5 py-1 text-[11px] font-semibold text-zinc-100 transition-colors hover:bg-[#2563EB] disabled:cursor-not-allowed disabled:opacity-50"
                            >
                              Approve
                            </button>
                          </div>
                        )}
                      </li>
                    );
                  })}
                </ol>
              )}
            </div>
          </section>

          {/* Outbox */}
          <section
            aria-label="Outbox"
            className="mw-pair-panel flex min-h-0 min-w-0 flex-col overflow-hidden rounded-[10px] border border-mw-border bg-mw-surface"
          >
            <div className="flex h-[36px] shrink-0 items-center justify-between gap-2 border-b border-mw-border px-3">
              <div className="flex items-center gap-1.5">
                <Mail className="size-4 shrink-0 text-mw-brand" aria-hidden="true" />
                <h2 className="text-[13px] font-bold tracking-[-0.015em] text-mw-ink">Outbox</h2>
              </div>
              <span
                className={clsx(
                  "inline-flex items-center rounded-[5px] border px-2 py-0.5 text-[11px] font-semibold leading-none",
                  outbox.length > 0
                    ? "border-amber-500/50 bg-amber-500/15 text-amber-300"
                    : "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
                )}
              >
                {connection === "online" ? `${outbox.length} sent` : "—"}
              </span>
            </div>

            <div className="mw-scroll min-h-0 flex-1 overflow-y-auto px-3 py-2">
              {connection === "loading" ? (
                <p className="text-[12px] text-mw-muted">Loading outbox…</p>
              ) : connection !== "online" ? (
                <p className="text-[12px] text-rose-300">Unavailable while gateway is offline.</p>
              ) : outbox.length === 0 ? (
                <div className="flex items-start gap-2 rounded-[7px] border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-2">
                  <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-emerald-300" aria-hidden="true" />
                  <div>
                    <p className="text-[12px] font-semibold text-emerald-300">No data sent</p>
                    <p className="text-[11px] text-emerald-200/80">Outgoing deliveries appear here.</p>
                  </div>
                </div>
              ) : (
                <ol className="divide-y divide-mw-border">
                  {outbox.map((item) => (
                    <li key={item.id} className="py-1.5 first:pt-0 last:pb-0">
                      <div className="flex items-center justify-between gap-1.5">
                        <span className="rounded-[4px] border border-blue-500/30 bg-[#17253D] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-blue-300">
                          {item.channel}
                        </span>
                        <time
                          dateTime={item.ts}
                          title={item.ts}
                          className="font-mono text-[10px] text-mw-muted tabular-nums"
                        >
                          {formatClock(item.ts, hydrated)}
                        </time>
                      </div>
                      <p className="mt-0.5 font-mono text-[11px] font-semibold break-all text-mw-ink">{item.to}</p>
                      {item.subject && <p className="text-[11px] font-medium text-mw-ink">{item.subject}</p>}
                      {item.body && (
                        <p className="line-clamp-2 text-[11px] whitespace-pre-wrap text-mw-muted" title={item.body}>
                          {item.body}
                        </p>
                      )}
                      {item.secrets_used.length > 0 && (
                        <p className="mt-0.5 font-mono text-[10px] text-mw-muted">
                          secrets: {item.secrets_used.join(", ")}
                        </p>
                      )}
                    </li>
                  ))}
                </ol>
              )}
            </div>
          </section>
        </div>

        {/* Live Activity Log */}
        <EventLogSection events={events} hydrated={hydrated} connection={connection} />
      </div>
    </div>
  );
}
