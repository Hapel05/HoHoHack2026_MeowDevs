"use client";

import clsx from "clsx";

import type { Approval, GateEvent } from "@/lib/agentgate-contract";
import type { ConnectionState, MascotState } from "@/lib/gate-meta";

export function MascotStrip({
  mascot,
  connection,
  events,
  approvals,
}: {
  mascot: MascotState;
  connection: ConnectionState;
  events: GateEvent[];
  approvals: Approval[];
}) {
  const ready = connection === "online";
  const decisionEvents = events.filter((e) => e.kind === "decision");
  const allowedCount = decisionEvents.filter((e) => e.decision === "allow").length;
  const blockedCount = decisionEvents.filter((e) => e.decision === "deny").length;
  const pendingCount = approvals.filter((a) => a.status === "pending").length;

  return (
    <section
      aria-label="Gateway status"
      className={clsx(
        "mw-summary mx-3 mt-2.5 flex min-h-[58px] flex-wrap items-center gap-3 rounded-[10px] border bg-mw-surface px-3.5 py-2 sm:mx-4",
        mascot.tone === "bad"
          ? "border-rose-500/50"
          : mascot.tone === "warn"
            ? "border-amber-500/50"
            : "border-mw-border",
      )}
    >
      <span className="inline-flex shrink-0 items-center justify-center overflow-hidden rounded-[8px] border border-slate-500/35 bg-[#96ABC6]/80 px-1.5 py-1">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={mascot.asset}
          alt={mascot.alt}
          width={50}
          height={39}
          className="-mb-1.5 h-[39px] w-[50px] shrink-0 object-contain [clip-path:inset(0_0_13%_0)]"
        />
      </span>

      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-baseline gap-x-2">
          <h1
            className={clsx(
              "text-[16px] leading-tight font-bold tracking-[-0.02em]",
              mascot.tone === "bad"
                ? "text-rose-300"
                : mascot.tone === "warn"
                  ? "text-amber-300"
                  : "text-zinc-100",
            )}
          >
            {mascot.headline}
          </h1>
          <span className="font-mono text-[11px] text-zinc-400">Meowwall MCP Gateway</span>
        </div>
        <p className="truncate text-[12px] text-zinc-400" title={mascot.subtitle}>
          {mascot.subtitle}
        </p>
      </div>

      <dl
        aria-label="Live gateway counts"
        className="ml-auto flex shrink-0 items-center divide-x divide-mw-border"
      >
        <StatCell label="Events" value={ready ? String(events.length) : "—"} valueClass="text-zinc-100" />
        <StatCell label="Allowed" value={ready ? String(allowedCount) : "—"} valueClass="text-emerald-300" />
        <StatCell label="Blocked" value={ready ? String(blockedCount) : "—"} valueClass="text-rose-300" />
        <StatCell label="Pending" value={ready ? String(pendingCount) : "—"} valueClass="text-amber-300" />
      </dl>
    </section>
  );
}

function StatCell({ label, value, valueClass }: { label: string; value: string; valueClass: string }) {
  return (
    <div className="min-w-[66px] px-3 text-left first:pl-0 last:pr-0">
      <dd className={clsx("text-[20px] leading-tight font-bold tracking-[-0.03em] tabular-nums", valueClass)}>
        {value}
      </dd>
      <dt className="text-[10px] font-medium text-mw-muted">{label}</dt>
    </div>
  );
}
