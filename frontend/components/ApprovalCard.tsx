"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import type { Approval } from "@/lib/types";
import { RiskBadge } from "./RiskBadge";

export function ApprovalCard({ approval, onDecided }: { approval: Approval; onDecided: () => void }) {
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [err, setErr] = useState<string | null>(null);

  async function decide(approve: boolean) {
    setBusy(true);
    setErr(null);
    try {
      await api.decideApproval(approval.id, approve, note || undefined);
      onDecided();
    } catch (e) {
      setErr(String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="rounded-lg border border-ink-800 bg-ink-900/60 p-4 space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="rounded bg-accent-600/30 px-2 py-0.5 font-mono text-xs text-accent-500">
          {approval.tool}
        </span>
        <RiskBadge risk={approval.risk} />
        <span className="text-[11px] font-mono text-ink-400">
          rule: {approval.rule_id} · approver: {approval.approver_role}
        </span>
      </div>
      {approval.reason && (
        <p className="text-sm text-ink-200">{approval.reason}</p>
      )}
      <pre className="max-h-48 overflow-auto rounded bg-ink-800/60 p-2 text-[11px] font-mono text-ink-200">
{JSON.stringify(approval.tool_args, null, 2)}
      </pre>
      <textarea
        className="w-full rounded border border-ink-700 bg-ink-900 p-2 text-xs"
        rows={2}
        placeholder="Optional note for the audit log…"
        value={note}
        onChange={(e) => setNote(e.target.value)}
      />
      <div className="flex items-center gap-2">
        <button
          onClick={() => decide(true)}
          disabled={busy}
          className="rounded bg-emerald-600 px-3 py-1.5 text-xs font-medium hover:bg-emerald-500 disabled:opacity-50"
        >
          Approve & execute
        </button>
        <button
          onClick={() => decide(false)}
          disabled={busy}
          className="rounded border border-red-500/50 px-3 py-1.5 text-xs font-medium text-red-300 hover:bg-red-500/20 disabled:opacity-50"
        >
          Reject
        </button>
        {err && <span className="text-xs text-red-400">{err}</span>}
      </div>
    </div>
  );
}
