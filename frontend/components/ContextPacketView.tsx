import type { ContextPacket } from "@/lib/types";

export function ContextPacketView({ packet }: { packet: ContextPacket }) {
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4 text-xs">
        <Stat label="Top score" value={packet.confidence.toFixed(3)} />
        <Stat label="Hits" value={String(packet.retrieved.length)} />
        <Stat
          label="Permitted sources"
          value={packet.permitted_sources.join(", ") || "—"}
        />
        <Stat
          label="Denied sources"
          value={packet.denied_sources.join(", ") || "—"}
        />
      </div>

      <div>
        <h3 className="mb-2 text-xs font-mono uppercase tracking-wide text-ink-400">
          Signals
        </h3>
        <div className="flex flex-wrap gap-2 text-xs">
          {Object.entries(packet.signals || {}).map(([k, v]) => (
            <span
              key={k}
              className={
                "rounded border border-ink-700 px-2 py-0.5 font-mono " +
                (v ? "text-amber-300" : "text-ink-400")
              }
            >
              {k}: {String(v)}
            </span>
          ))}
        </div>
      </div>

      <div>
        <h3 className="mb-2 text-xs font-mono uppercase tracking-wide text-ink-400">
          Retrieved ({packet.retrieved.length})
        </h3>
        <ul className="space-y-2 text-sm">
          {packet.retrieved.map((h) => (
            <li
              key={h.id}
              className="rounded border border-ink-800 bg-ink-900 p-3"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium text-ink-100">{h.title}</span>
                <span className="font-mono text-xs text-ink-400">
                  score={h.score.toFixed(3)}
                </span>
              </div>
              <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-ink-400">
                <span className="font-mono">{h.source_kind}:{h.source_name}</span>
                {h.project && <span>· {h.project}</span>}
                {h.owner_email && <span>· {h.owner_email}</span>}
                {h.stale && (
                  <span className="rounded bg-amber-500/20 px-1.5 py-0.5 text-[10px] font-mono uppercase text-amber-300">
                    stale
                  </span>
                )}
              </div>
              {h.snippet && (
                <p className="mt-2 text-xs text-ink-300">{h.snippet}</p>
              )}
            </li>
          ))}
        </ul>
      </div>

      {packet.graph?.length > 0 && (
        <div>
          <h3 className="mb-2 text-xs font-mono uppercase tracking-wide text-ink-400">
            Graph neighborhood
          </h3>
          <ul className="grid grid-cols-2 gap-2 text-xs">
            {packet.graph.map((g, i) => (
              <li
                key={i}
                className="rounded border border-ink-800 bg-ink-900 p-2"
              >
                <span className="font-mono text-ink-400">{g.edge}</span>{" "}
                <span className="text-ink-100">{g.label}</span>
                {g.type && (
                  <span className="text-ink-500"> · {g.type}</span>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded border border-ink-800 bg-ink-900 p-3">
      <div className="text-[10px] font-mono uppercase tracking-wide text-ink-400">
        {label}
      </div>
      <div className="mt-1 break-words text-ink-100">{value}</div>
    </div>
  );
}
