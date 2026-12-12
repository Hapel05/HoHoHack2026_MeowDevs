"use client";

import clsx from "clsx";
import { RotateCcw } from "lucide-react";

import type { ConnectionState } from "@/lib/gate-meta";

export function SiteHeader({
  connection,
  resetting,
  onReset,
}: {
  connection: ConnectionState;
  resetting: boolean;
  onReset: () => void;
}) {
  return (
    <header className="flex items-center justify-between gap-3 border-b border-mw-border bg-mw-surface px-4">
      <div className="flex min-w-0 items-center gap-2.5">
        <span className="inline-flex shrink-0 items-center justify-center rounded-[7px] border border-slate-500/35 bg-[#96ABC6]/80 px-1.5 py-0.5">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src="/meowwall/logo-mark-holiday.svg"
            alt=""
            aria-hidden="true"
            width={28}
            height={24}
            className="h-6 w-7 shrink-0 object-contain"
          />
        </span>
        <span
          className="font-display text-[22px] leading-none font-extrabold tracking-[-0.055em] text-zinc-100 select-none"
          aria-label="Meowwall"
        >
          meowwall.
        </span>
      </div>

      <div className="flex shrink-0 items-center gap-2">
        <span className="hidden rounded-[5px] border border-slate-800 bg-[#0B0F18] px-2 py-1 font-mono text-[11px] leading-none text-zinc-400 sm:inline-flex">
          HoHoHack
        </span>

        <span
          role="status"
          className={clsx(
            "inline-flex items-center gap-1.5 rounded-[5px] border px-2 py-1 text-[11px] font-semibold leading-none whitespace-nowrap",
            connection === "online" && "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
            connection === "offline" && "border-rose-500/50 bg-rose-500/15 text-rose-300",
            connection === "error" && "border-rose-500/50 bg-rose-500/15 text-rose-300",
            connection === "loading" && "border-slate-700 bg-slate-800/70 text-zinc-300",
          )}
        >
          <span aria-hidden="true" className="size-1.5 rounded-full bg-current" />
          {connection === "online" && "Gateway live"}
          {connection === "offline" && "Gateway offline"}
          {connection === "error" && "Auth error"}
          {connection === "loading" && "Connecting…"}
        </span>

        <button
          type="button"
          onClick={onReset}
          disabled={resetting || connection === "offline"}
          className="inline-flex cursor-pointer items-center gap-1.5 rounded-[7px] border border-slate-700 bg-[#0D121D] px-2.5 py-1.5 text-[12px] font-semibold text-zinc-100 transition-colors hover:border-slate-600 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <RotateCcw className={clsx("size-3.5 shrink-0", resetting && "animate-spin")} aria-hidden="true" />
          <span>{resetting ? "Resetting…" : "Reset demo"}</span>
        </button>
      </div>
    </header>
  );
}
