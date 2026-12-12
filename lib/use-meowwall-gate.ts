"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import {
  apiError,
  approval as approvalSchema,
  approvalsResponse,
  demoState as demoStateSchema,
  eventsResponse,
  outboxResponse,
  safeguards as safeguardsSchema,
  sessionsResponse,
  type Approval,
  type DemoState,
  type GateEvent,
  type OutboxItem,
  type Safeguards,
  type Session,
} from "@/lib/agentgate-contract";
import type { ConnectionState, SwitchableRule } from "@/lib/gate-meta";

const POLL_INTERVAL_MS = 1000;

export type MeowwallGateController = {
  connection: ConnectionState;
  bannerError: string | null;
  actionError: string | null;
  events: GateEvent[];
  approvals: Approval[];
  safeguards: Safeguards | null;
  sessions: Session[];
  outbox: OutboxItem[];
  demo: DemoState | null;
  demoUnavailable: boolean;
  nowMs: number;
  busyRule: SwitchableRule | null;
  busyApprovalId: string | null;
  resetting: boolean;
  toggleSafeguard: (rule: SwitchableRule) => Promise<void>;
  resolveApproval: (id: string, decision: "approve" | "deny") => Promise<void>;
  resetGateway: () => Promise<boolean>;
  dismissActionError: () => void;
};

export function useMeowwallGate(): MeowwallGateController {
  const [connection, setConnection] = useState<ConnectionState>("loading");
  const [bannerError, setBannerError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const [events, setEvents] = useState<GateEvent[]>([]);
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [safeguards, setSafeguards] = useState<Safeguards | null>(null);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [outbox, setOutbox] = useState<OutboxItem[]>([]);
  const [demo, setDemo] = useState<DemoState | null>(null);
  const [demoUnavailable, setDemoUnavailable] = useState(false);

  const [busyRule, setBusyRule] = useState<SwitchableRule | null>(null);
  const [busyApprovalId, setBusyApprovalId] = useState<string | null>(null);
  const [resetting, setResetting] = useState(false);
  const [nowMs, setNowMs] = useState<number>(0);

  const inFlightRef = useRef(false);

  const fetchAll = useCallback(async (signal?: AbortSignal) => {
    if (inFlightRef.current) return;
    inFlightRef.current = true;

    try {
      const [eventsRes, approvalsRes, safeguardsRes, sessionsRes, outboxRes, demoRes] = await Promise.all([
        fetch("/api/gate/events", { cache: "no-store", signal }),
        fetch("/api/gate/approvals", { cache: "no-store", signal }),
        fetch("/api/gate/safeguards", { cache: "no-store", signal }),
        fetch("/api/gate/sessions", { cache: "no-store", signal }),
        fetch("/api/gate/outbox", { cache: "no-store", signal }),
        fetch("/api/gate/demo", { cache: "no-store", signal }),
      ]);

      const coreResponses = [eventsRes, approvalsRes, safeguardsRes, sessionsRes, outboxRes];
      if (coreResponses.some((res) => res.status === 503)) {
        setConnection("offline");
        setBannerError("Meowwall backend offline (HTTP 503). Retrying every 1s.");
        return;
      }

      if (coreResponses.some((res) => res.status === 401 || res.status === 403)) {
        setConnection("error");
        setBannerError("Panel authorization failed. Verify AGENTGATE_PANEL_TOKEN in .env.local.");
        return;
      }

      const [eventsJson, approvalsJson, safeguardsJson, sessionsJson, outboxJson] = await Promise.all(
        coreResponses.map((res) => (res.ok ? res.json() : null)),
      );

      if (eventsJson) {
        const parsed = eventsResponse.safeParse(eventsJson);
        if (parsed.success) setEvents(parsed.data.events);
      }
      if (approvalsJson) {
        const parsed = approvalsResponse.safeParse(approvalsJson);
        if (parsed.success) setApprovals(parsed.data.approvals);
      }
      if (safeguardsJson) {
        const parsed = safeguardsSchema.safeParse(safeguardsJson);
        if (parsed.success) setSafeguards(parsed.data);
      }
      if (sessionsJson) {
        const parsed = sessionsResponse.safeParse(sessionsJson);
        if (parsed.success) setSessions(parsed.data.sessions);
      }
      if (outboxJson) {
        const parsed = outboxResponse.safeParse(outboxJson);
        if (parsed.success) setOutbox(parsed.data.items);
      }

      if (demoRes.status === 503) {
        setDemoUnavailable(true);
        setDemo(null);
      } else if (demoRes.ok) {
        const demoJson: unknown = await demoRes.json();
        const parsed = demoStateSchema.safeParse(demoJson);
        if (parsed.success) {
          setDemo(parsed.data);
          setDemoUnavailable(false);
        }
      }

      setConnection("online");
      setBannerError(null);
      setNowMs(Date.now());
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setConnection("offline");
      setBannerError("Unable to reach /api/gate/*. Retrying every 1s.");
    } finally {
      inFlightRef.current = false;
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const initialTimer = window.setTimeout(() => {
      void fetchAll(controller.signal);
    }, 0);

    const timer = window.setInterval(() => {
      void fetchAll();
    }, POLL_INTERVAL_MS);

    return () => {
      controller.abort();
      window.clearTimeout(initialTimer);
      window.clearInterval(timer);
    };
  }, [fetchAll]);

  const toggleSafeguard = useCallback(
    async (rule: SwitchableRule) => {
      if (!safeguards || busyRule) return;
      const nextValue = !safeguards[rule];
      setBusyRule(rule);
      setActionError(null);

      try {
        const response = await fetch("/api/gate/safeguards", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ [rule]: nextValue }),
        });

        if (!response.ok) {
          const parsedErr = apiError.safeParse(await response.json().catch(() => null));
          setActionError(parsedErr.success ? parsedErr.data.error.message : `Failed to toggle ${rule} (${response.status}).`);
          return;
        }

        const parsed = safeguardsSchema.safeParse(await response.json());
        if (parsed.success) setSafeguards(parsed.data);
        void fetchAll();
      } catch {
        setActionError(`Network error while updating ${rule}.`);
      } finally {
        setBusyRule(null);
      }
    },
    [busyRule, fetchAll, safeguards],
  );

  const resolveApproval = useCallback(
    async (id: string, decision: "approve" | "deny") => {
      if (busyApprovalId) return;
      setBusyApprovalId(id);
      setActionError(null);

      try {
        const response = await fetch(`/api/gate/approvals/${encodeURIComponent(id)}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ decision }),
        });

        if (!response.ok) {
          const parsedErr = apiError.safeParse(await response.json().catch(() => null));
          setActionError(
            parsedErr.success ? parsedErr.data.error.message : `Failed to submit decision (${response.status}).`,
          );
          void fetchAll();
          return;
        }

        const parsed = approvalSchema.safeParse(await response.json());
        if (parsed.success) {
          setApprovals((prev) => prev.map((item) => (item.id === id ? parsed.data : item)));
        }
        void fetchAll();
      } catch {
        setActionError("Network error while submitting approval decision.");
      } finally {
        setBusyApprovalId(null);
      }
    },
    [busyApprovalId, fetchAll],
  );

  const resetGateway = useCallback(async () => {
    if (resetting) return false;
    setResetting(true);
    setActionError(null);

    try {
      const response = await fetch("/api/gate/reset", { method: "POST" });
      if (!response.ok) {
        const parsedErr = apiError.safeParse(await response.json().catch(() => null));
        setActionError(parsedErr.success ? parsedErr.data.error.message : `Reset failed (${response.status}).`);
        return false;
      }
      await fetchAll();
      return true;
    } catch {
      setActionError("Network error while resetting gateway.");
      return false;
    } finally {
      setResetting(false);
    }
  }, [fetchAll, resetting]);

  const dismissActionError = useCallback(() => setActionError(null), []);

  return {
    connection,
    bannerError,
    actionError,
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
    resetting,
    toggleSafeguard,
    resolveApproval,
    resetGateway,
    dismissActionError,
  };
}
