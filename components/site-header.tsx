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
      <div className="flex min-w-0 items-center gap-2">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src="/meowwall/logo-mark-holiday.svg"
          alt=""
          aria-hidden="true"
          width={36}
          height={32}
          className="h-8 w-9 shrink-0 object-contain"
        />
        <span
          className="font-display text-[22px] leading-none font-extrabold tracking-[-0.055em] text-mw-brand select-none"
          aria-label="Meowwall"
        >
          meowwall.
        </span>
      </div>

      <div className="flex shrink-0 items-center gap-2">
        <span className="hidden rounded-[5px] border border-mw-border px-2 py-1 font-mono text-[11px] leading-none text-mw-muted sm:inline-flex">
          HoHoHack
        </span>

        <span
          role="status"
          className={clsx(
            "inline-flex items-center gap-1.5 rounded-[5px] px-2 py-1 text-[11px] font-semibold leading-none whitespace-nowrap",
            connection === "online" && "bg-mw-success-bg text-mw-success",
            connection === "offline" && "bg-mw-danger-bg text-mw-danger",
            connection === "error" && "bg-mw-danger-bg text-mw-danger",
            connection === "loading" && "bg-[#EDF1F6] text-mw-muted",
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
          className="inline-flex cursor-pointer items-center gap-1.5 rounded-[7px] border border-mw-border bg-mw-surface px-2.5 py-1.5 text-[12px] font-semibold text-mw-ink transition-colors hover:bg-[#EDF2F8] disabled:cursor-not-allowed disabled:opacity-50"
        >
          <RotateCcw className={clsx("size-3.5 shrink-0", resetting && "animate-spin")} aria-hidden="true" />
          <span>{resetting ? "Resetting…" : "Reset demo"}</span>
        </button>
      </div>
    </header>
  );
}
