"use client";

import { useEffect, useState } from "react";
import { api, getToken } from "@/lib/api";
import type { Policy } from "@/lib/types";
import { Card } from "@/components/Card";
import { PolicyCard } from "@/components/PolicyCard";

export default function PoliciesPage() {
  const [policies, setPolicies] = useState<Policy[] | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!getToken()) {
      setErr("Pick a persona first.");
      return;
    }
    api.listPolicies().then(setPolicies).catch((e) => setErr(String(e)));
  }, []);

  if (err) return <p className="text-ink-300">{err}</p>;
  if (!policies) return <p className="text-ink-400">Loading…</p>;

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-medium tracking-tight">Policies</h1>
        <p className="mt-1 text-sm text-ink-400">
          Rule-based policy authored in YAML at <span className="font-mono">policies/default_policy.yaml</span>. Rules evaluate in order; first deny, require_approval, or clarify wins.
        </p>
      </header>

      <div className="space-y-3">
        {policies.map((p) => (
          <PolicyCard key={p.rule_id} policy={p} />
        ))}
      </div>

      <Card title="How rules are evaluated">
        <ol className="list-decimal space-y-1 pl-5 text-sm text-ink-300">
          <li>
            Build a request context from the user role, the proposed tool + args,
            the classified risk, packet signals, and source tags.
          </li>
          <li>Walk rules in declaration order.</li>
          <li>
            On the first <span className="font-mono">deny</span>,{" "}
            <span className="font-mono">require_approval</span>, or{" "}
            <span className="font-mono">clarify</span>, return that decision.
          </li>
          <li>
            Otherwise return the most-recent <span className="font-mono">allow</span>{" "}
            (or default allow if no rule matched).
          </li>
        </ol>
      </Card>
    </div>
  );
}
