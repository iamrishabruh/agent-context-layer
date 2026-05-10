import type { AuditEvent } from "@/lib/types";

const KIND_COLOR: Record<string, string> = {
  request_received: "bg-accent-600",
  context_built: "bg-blue-500",
  plan_generated: "bg-emerald-500",
  risk_classified: "bg-amber-500",
  policy_decision: "bg-purple-500",
  policy_precheck: "bg-purple-500",
  tool_executed: "bg-emerald-500",
  approval_requested: "bg-amber-500",
  approval_decided: "bg-emerald-500",
  denied: "bg-red-500",
  clarify: "bg-sky-500",
  failed: "bg-red-500",
};

export function AuditTimeline({ events }: { events: AuditEvent[] }) {
  if (!events.length) {
    return <p className="text-xs text-ink-400">No audit events yet.</p>;
  }
  return (
    <ol className="relative space-y-3 border-l border-ink-700 pl-4">
      {events.map((e) => (
        <li key={e.id} className="relative">
          <span
            className={
              "absolute -left-[21px] mt-1 h-2 w-2 rounded-full " +
              (KIND_COLOR[e.kind] ?? "bg-ink-400")
            }
          />
          <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1 text-xs">
            <span className="font-mono text-ink-400">
              {new Date(e.created_at).toLocaleTimeString()}
            </span>
            <span className="rounded bg-ink-800 px-1.5 py-0.5 font-mono text-[10px] uppercase text-ink-200">
              {e.kind}
            </span>
            <span className="text-ink-100">{e.summary}</span>
            <span className="text-ink-500">· {e.actor}</span>
          </div>
        </li>
      ))}
    </ol>
  );
}
