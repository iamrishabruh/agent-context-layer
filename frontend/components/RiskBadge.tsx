export function RiskBadge({ risk }: { risk: "low" | "medium" | "high" }) {
  const cls =
    risk === "high"
      ? "bg-risk-high/20 text-risk-high border-risk-high/40"
      : risk === "medium"
      ? "bg-risk-medium/20 text-risk-medium border-risk-medium/40"
      : "bg-risk-low/20 text-risk-low border-risk-low/40";
  return (
    <span
      className={
        "inline-block rounded border px-2 py-0.5 text-[11px] font-mono uppercase " +
        cls
      }
    >
      risk: {risk}
    </span>
  );
}
