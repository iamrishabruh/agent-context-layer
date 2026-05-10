"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import type { ContextPacket } from "@/lib/types";
import { Card } from "@/components/Card";
import { ContextPacketView } from "@/components/ContextPacketView";

export default function ContextPage() {
  const [query, setQuery] = useState("Grove pilot launch checklist");
  const [packet, setPacket] = useState<ContextPacket | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function search() {
    setBusy(true);
    setErr(null);
    try {
      const p = await api.searchContext(query);
      setPacket(p);
    } catch (e) {
      setErr(String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-medium tracking-tight">Context</h1>
        <p className="mt-1 text-sm text-ink-400">
          Inspect the same scoped packet the agent receives. Changing personas changes which sources are visible.
        </p>
      </header>

      <Card title="Search">
        <div className="flex gap-2">
          <input
            className="flex-1 rounded border border-ink-700 bg-ink-900 px-3 py-2 text-sm"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") search();
            }}
          />
          <button
            onClick={search}
            disabled={busy || !query.trim()}
            className="rounded bg-accent-600 px-4 py-2 text-sm font-medium text-white hover:bg-accent-500 disabled:opacity-50"
          >
            {busy ? "Searching…" : "Search"}
          </button>
        </div>
        {err && <p className="mt-2 text-xs text-red-400">{err}</p>}
      </Card>

      {packet && (
        <Card title="Context packet">
          <ContextPacketView packet={packet} />
        </Card>
      )}
    </div>
  );
}
