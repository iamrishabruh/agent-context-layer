import type { Policy } from "@/lib/types";

export function PolicyCard({ policy }: { policy: Policy }) {
  const decision = (policy.then?.decision as string) ?? "allow";
  const tone =
    decision === "deny"
      ? "border-red-500/40 text-red-300"
      : decision === "require_approval"
      ? "border-amber-500/40 text-amber-300"
      : decision === "clarify"
      ? "border-sky-500/40 text-sky-300"
      : "border-emerald-500/40 text-emerald-300";
  return (
    <div className="rounded-lg border border-ink-800 bg-ink-900/60 p-4 space-y-2">
      <div className="flex items-center gap-2">
        <span className="font-mono text-sm text-ink-100">{policy.rule_id}</span>
        <span
          className={
            "rounded border px-2 py-0.5 text-[10px] font-mono uppercase " + tone
          }
        >
          {decision}
        </span>
        {policy.enabled === false && (
          <span className="text-[10px] text-ink-500 font-mono uppercase">disabled</span>
        )}
      </div>
      {policy.description && (
        <p className="text-xs text-ink-300">{policy.description}</p>
      )}
      <div className="grid grid-cols-2 gap-2 text-[11px] font-mono">
        <div className="rounded bg-ink-800/60 p-2">
          <div className="mb-1 uppercase tracking-wide text-ink-400">when</div>
          <pre className="text-ink-200 whitespace-pre-wrap">
{JSON.stringify(policy.when, null, 2)}
          </pre>
        </div>
        <div className="rounded bg-ink-800/60 p-2">
          <div className="mb-1 uppercase tracking-wide text-ink-400">then</div>
          <pre className="text-ink-200 whitespace-pre-wrap">
{JSON.stringify(policy.then, null, 2)}
          </pre>
        </div>
      </div>
    </div>
  );
}
