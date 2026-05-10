"use client";

import { useEffect, useState } from "react";
import { api, getToken } from "@/lib/api";
import type { AuditEvent } from "@/lib/types";
import { AuditTimeline } from "@/components/AuditTimeline";
import { Card } from "@/components/Card";

export default function AuditPage() {
  const [events, setEvents] = useState<AuditEvent[] | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!getToken()) {
      setErr("Pick a persona first.");
      return;
    }
    api.listAudit().then((rows) => setEvents([...rows].reverse())).catch((e) => setErr(String(e)));
  }, []);

  if (err) return <p className="text-ink-300">{err}</p>;
  if (!events) return <p className="text-ink-400">Loading…</p>;

  const byRequest = new Map<string, AuditEvent[]>();
  for (const e of events) {
    const k = e.request_id ?? "(unbound)";
    if (!byRequest.has(k)) byRequest.set(k, []);
    byRequest.get(k)!.push(e);
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-medium tracking-tight">Audit</h1>
        <p className="mt-1 text-sm text-ink-400">
          Append-only ledger of every step the system takes, grouped by request.
        </p>
      </header>

      {Array.from(byRequest.entries()).map(([req, rows]) => (
        <Card
          key={req}
          title={req === "(unbound)" ? "Unbound events" : `Request ${req.slice(0, 8)}…`}
          subtitle={`${rows.length} events · trace ${rows[0]?.trace_id?.slice(0, 12)}…`}
        >
          <AuditTimeline events={rows} />
        </Card>
      ))}
    </div>
  );
}
