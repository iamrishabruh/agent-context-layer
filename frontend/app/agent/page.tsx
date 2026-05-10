"use client";

import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import type { AgentTrace } from "@/lib/types";
import { Card } from "@/components/Card";
import { ContextPacketView } from "@/components/ContextPacketView";
import { PlanView } from "@/components/PlanView";
import { AuditTimeline } from "@/components/AuditTimeline";

const EXAMPLES = [
  "Create a follow-up task for the owner of the Grove pilot if the latest launch checklist shows unresolved compliance items.",
  "Draft an email to client@grove-customer.example confirming the pilot kickoff next week.",
  "Mark the Grove workflow as won.",
  "What is in the Q4 revenue memo?",
  "Summarize the Harbor migration playbook.",
];

function AgentPageBody() {
  const params = useSearchParams();
  const initialId = params?.get("request_id") ?? null;

  const [query, setQuery] = useState(EXAMPLES[0]);
  const [trace, setTrace] = useState<AgentTrace | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!initialId) return;
    api.getRequest(initialId).then(setTrace).catch((e) => setErr(String(e)));
  }, [initialId]);

  async function submit() {
    setBusy(true);
    setErr(null);
    try {
      const t = await api.submitRequest(query);
      setTrace(t);
    } catch (e) {
      setErr(String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-medium tracking-tight">Agent</h1>
        <p className="mt-1 text-sm text-ink-400">
          Submit a workflow request. The orchestrator builds a context packet, runs the model provider, classifies risk, evaluates policy, and either executes a tool, requests approval, denies, or asks for clarification.
        </p>
      </header>

      <Card title="Request">
        <textarea
          className="w-full rounded border border-ink-700 bg-ink-900 p-3 text-sm font-mono"
          rows={3}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <button
            onClick={submit}
            disabled={busy || !query.trim()}
            className="rounded bg-accent-600 px-4 py-2 text-sm font-medium text-white hover:bg-accent-500 disabled:opacity-50"
          >
            {busy ? "Running…" : "Run agent"}
          </button>
          <span className="text-[11px] text-ink-400">examples:</span>
          {EXAMPLES.map((x, i) => (
            <button
              key={i}
              onClick={() => setQuery(x)}
              className="rounded border border-ink-700 px-2 py-1 text-[11px] text-ink-300 hover:bg-ink-800"
            >
              {x.slice(0, 40)}…
            </button>
          ))}
        </div>
        {err && <p className="mt-2 text-xs text-red-400">{err}</p>}
      </Card>

      {trace && (
        <>
          <Card
            title="Final result"
            right={
              <span className="font-mono text-xs uppercase text-ink-300">
                {trace.final_status}
              </span>
            }
          >
            <p className="text-sm text-ink-100">{trace.final_message}</p>
          </Card>

          <Card title="Context packet">
            <ContextPacketView packet={trace.packet} />
          </Card>

          <Card title="Plan & actions">
            <PlanView plan={trace.plan} actions={trace.actions} />
          </Card>

          <Card title="Audit timeline">
            <AuditTimeline events={trace.audit} />
          </Card>
        </>
      )}
    </div>
  );
}

export default function AgentPage() {
  return (
    <Suspense fallback={<p className="text-ink-400">Loading…</p>}>
      <AgentPageBody />
    </Suspense>
  );
}
