"use client";

import { useEffect, useState } from "react";
import { api, getToken } from "@/lib/api";
import type { Approval } from "@/lib/types";
import { ApprovalCard } from "@/components/ApprovalCard";
import { Card } from "@/components/Card";

export default function ApprovalsPage() {
  const [approvals, setApprovals] = useState<Approval[] | null>(null);
  const [err, setErr] = useState<string | null>(null);

  function load() {
    if (!getToken()) {
      setErr("Pick a persona first.");
      return;
    }
    api.listApprovals().then(setApprovals).catch((e) => setErr(String(e)));
  }

  useEffect(load, []);

  if (err) return <p className="text-ink-300">{err}</p>;
  if (!approvals) return <p className="text-ink-400">Loading…</p>;

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-medium tracking-tight">Approvals</h1>
        <p className="mt-1 text-sm text-ink-400">
          Pending agent actions awaiting human review. Only personas with the required role can decide.
        </p>
      </header>

      {approvals.length === 0 ? (
        <Card>
          <p className="text-sm text-ink-300">
            No approvals visible to the current persona. Switch to a manager or
            exec persona to view manager-required approvals.
          </p>
        </Card>
      ) : (
        <div className="space-y-3">
          {approvals.map((a) => (
            <ApprovalCard key={a.id} approval={a} onDecided={load} />
          ))}
        </div>
      )}
    </div>
  );
}
