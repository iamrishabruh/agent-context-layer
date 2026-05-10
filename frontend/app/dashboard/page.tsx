"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api, getToken } from "@/lib/api";
import type { DashboardSummary } from "@/lib/types";
import { Card } from "@/components/Card";

export default function DashboardPage() {
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!getToken()) {
      setErr("Pick a persona in the top-right to log in.");
      return;
    }
    api.dashboard().then(setData).catch((e) => setErr(String(e)));
  }, []);

  if (err) return <p className="text-ink-300">{err}</p>;
  if (!data) return <p className="text-ink-400">Loading…</p>;

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-medium tracking-tight">Dashboard</h1>
        <p className="mt-1 text-sm text-ink-400">
          Overview of sources, agent activity, and pending approvals.
        </p>
      </header>

      <div className="grid grid-cols-3 gap-4">
        <Stat label="Sources" value={data.sources_count} />
        <Stat label="Agent requests" value={data.requests_count} />
        <Stat label="Pending approvals" value={data.pending_approvals} accent />
      </div>

      <Card title="Recent agent requests">
        {data.recent_requests.length === 0 ? (
          <p className="text-xs text-ink-400">No requests yet.</p>
        ) : (
          <ul className="divide-y divide-ink-800">
            {data.recent_requests.map((r) => (
              <li key={r.id} className="py-2 text-sm">
                <Link
                  className="block hover:underline"
                  href={`/agent?request_id=${r.id}`}
                >
                  <span className="font-mono text-[11px] text-ink-400">
                    {new Date(r.created_at).toLocaleString()}
                  </span>{" "}
                  <span className="rounded bg-ink-800 px-1.5 py-0.5 font-mono text-[10px] uppercase text-ink-300">
                    {r.status}
                  </span>{" "}
                  <span className="text-ink-100">{r.query}</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card title="Recent audit events">
        <ul className="divide-y divide-ink-800">
          {data.recent_audit.map((e) => (
            <li
              key={e.id}
              className="flex items-center justify-between gap-2 py-2 text-sm"
            >
              <span className="font-mono text-[10px] uppercase text-ink-400">
                {e.kind}
              </span>
              <span className="flex-1 truncate text-ink-200">{e.summary}</span>
              <span className="text-[11px] text-ink-500">{e.actor}</span>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}

function Stat({
  label,
  value,
  accent,
}: {
  label: string;
  value: number;
  accent?: boolean;
}) {
  return (
    <div
      className={
        "rounded-lg border p-4 " +
        (accent ? "border-amber-500/40 bg-amber-500/5" : "border-ink-800 bg-ink-900/60")
      }
    >
      <div className="text-[10px] font-mono uppercase tracking-wide text-ink-400">
        {label}
      </div>
      <div className="mt-2 text-3xl font-semibold text-ink-100">{value}</div>
    </div>
  );
}
