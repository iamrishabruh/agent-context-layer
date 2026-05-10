import type { AgentAction, AgentPlan } from "@/lib/types";
import { RiskBadge } from "./RiskBadge";

export function PlanView({
  plan,
  actions,
}: {
  plan: AgentPlan | null;
  actions: AgentAction[];
}) {
  if (!plan) {
    return (
      <p className="text-xs text-ink-400">
        No plan was produced (request was denied or required clarification).
      </p>
    );
  }
  return (
    <div className="space-y-3">
      <div className="rounded border border-ink-800 bg-ink-900 p-3 text-sm">
        <div className="text-xs font-mono text-ink-400">
          provider: {plan.provider} / model: {plan.model} · confidence={plan.confidence.toFixed(3)}
        </div>
        <p className="mt-1 text-ink-100 font-medium">{plan.summary}</p>
        <p className="mt-2 whitespace-pre-wrap text-ink-300 text-xs">{plan.rationale}</p>
      </div>
      <ul className="space-y-2">
        {actions.map((a) => (
          <li
            key={a.id}
            className="rounded border border-ink-800 bg-ink-900 p-3 text-sm"
          >
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded bg-accent-600/30 px-2 py-0.5 font-mono text-xs text-accent-500">
                {a.tool}
              </span>
              <RiskBadge risk={a.risk} />
              <span className="rounded border border-ink-700 px-2 py-0.5 font-mono text-[11px] uppercase text-ink-300">
                {a.status}
              </span>
            </div>
            <pre className="mt-2 max-h-48 overflow-auto rounded bg-ink-800/60 p-2 text-[11px] font-mono text-ink-200">
{JSON.stringify(a.args, null, 2)}
            </pre>
            {a.result && (
              <pre className="mt-2 max-h-48 overflow-auto rounded bg-ink-800/40 p-2 text-[11px] font-mono text-ink-300">
{JSON.stringify(a.result, null, 2)}
              </pre>
            )}
            {a.reason && (
              <p className="mt-2 text-xs text-amber-300">{a.reason}</p>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
