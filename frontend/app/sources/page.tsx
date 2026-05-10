"use client";

import { useEffect, useState } from "react";
import { api, getToken } from "@/lib/api";
import type { Source } from "@/lib/types";
import { Card } from "@/components/Card";

export default function SourcesPage() {
  const [sources, setSources] = useState<Source[] | null>(null);
  const [perms, setPerms] = useState<{
    role: string;
    permitted: any[];
    denied: any[];
  } | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function load() {
    if (!getToken()) {
      setErr("Pick a persona to view sources.");
      return;
    }
    setErr(null);
    Promise.all([api.listSources(), api.sourcePermissions()])
      .then(([s, p]) => {
        setSources(s);
        setPerms(p);
      })
      .catch((e) => setErr(String(e)));
  }

  useEffect(load, []);

  async function resync() {
    setBusy(true);
    try {
      await api.syncSources();
      load();
    } finally {
      setBusy(false);
    }
  }

  if (err) return <p className="text-ink-300">{err}</p>;
  if (!sources || !perms) return <p className="text-ink-400">Loading…</p>;

  return (
    <div className="space-y-6">
      <header className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-medium tracking-tight">Sources</h1>
          <p className="mt-1 text-sm text-ink-400">
            Connected (mock) sources and their per-role visibility.
          </p>
        </div>
        <button
          onClick={resync}
          disabled={busy}
          className="rounded border border-ink-700 bg-ink-800 px-3 py-1.5 text-xs font-medium hover:bg-ink-700 disabled:opacity-50"
        >
          {busy ? "Syncing…" : "Re-sync from fixtures"}
        </button>
      </header>

      <Card
        title={`Permissions for role: ${perms.role}`}
        subtitle="Sources are scoped at retrieval time. Denied sources never reach the agent."
      >
        <div className="grid grid-cols-2 gap-4 text-sm">
          <div>
            <h3 className="mb-2 text-xs font-mono uppercase text-emerald-400">
              Permitted ({perms.permitted.length})
            </h3>
            <ul className="space-y-1">
              {perms.permitted.map((s, i) => (
                <li
                  key={i}
                  className="rounded border border-ink-800 bg-ink-900 p-2"
                >
                  <span className="font-mono text-xs text-ink-300">
                    {s.kind}:
                  </span>{" "}
                  <span className="text-ink-100">{s.name}</span>
                  {s.tags?.length > 0 && (
                    <span className="ml-2 text-[10px] text-ink-500">
                      [{s.tags.join(", ")}]
                    </span>
                  )}
                </li>
              ))}
            </ul>
          </div>
          <div>
            <h3 className="mb-2 text-xs font-mono uppercase text-red-400">
              Denied ({perms.denied.length})
            </h3>
            <ul className="space-y-1">
              {perms.denied.length === 0 ? (
                <li className="text-xs text-ink-400">All sources visible.</li>
              ) : (
                perms.denied.map((s, i) => (
                  <li
                    key={i}
                    className="rounded border border-red-500/30 bg-red-500/5 p-2"
                  >
                    <span className="font-mono text-xs text-ink-300">
                      {s.kind}:
                    </span>{" "}
                    <span className="text-ink-100">{s.name}</span>
                    <span className="ml-2 text-[10px] text-red-300">
                      requires: {s.required_role}
                    </span>
                  </li>
                ))
              )}
            </ul>
          </div>
        </div>
      </Card>

      <Card title="All sources">
        <table className="w-full text-sm">
          <thead className="text-left text-xs text-ink-400">
            <tr>
              <th className="py-1">kind</th>
              <th>name</th>
              <th>tags</th>
              <th>requires</th>
              <th>last sync</th>
            </tr>
          </thead>
          <tbody>
            {sources.map((s) => (
              <tr key={s.id} className="border-t border-ink-800">
                <td className="py-2 font-mono text-xs text-ink-300">{s.kind}</td>
                <td className="py-2">{s.name}</td>
                <td className="py-2 text-xs text-ink-400">
                  {s.tags.join(", ")}
                </td>
                <td className="py-2 text-xs">{s.required_role}</td>
                <td className="py-2 text-xs text-ink-400">
                  {s.last_synced_at ? new Date(s.last_synced_at).toLocaleString() : "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
}
