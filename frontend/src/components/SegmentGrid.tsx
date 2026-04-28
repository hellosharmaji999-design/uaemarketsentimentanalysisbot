"use client";

/**
 * 2-D segment heatmap: rows = nationality clusters, cols = archetypes.
 * Cell value is the per-cell action share for the chosen idea. Click a
 * cell to drill in (parent owns the modal).
 */

const NATIONALITIES = [
  "emirati",
  "western_expat",
  "arab_expat",
  "south_asian_professional",
  "south_asian_working_class",
  "filipino_se_asian",
  "other",
];

const ARCHETYPES = [
  "mandatory_motor",
  "mandatory_health",
  "self_paid_health",
  "life_savings",
  "home_contents",
  "specialty",
];

function color(score: number): string {
  if (score < 0.02) return "#f4f4f5"; // zinc-100
  const pct = Math.min(1, Math.max(0, score));
  return `hsl(150 ${50 + pct * 30}% ${88 - pct * 45}%)`;
}

export type SegmentGridProps = {
  /** by_nationality_archetype[nat][arch][stake][idea_id] = share */
  data: Record<
    string,
    Record<string, Record<string, Record<string, number>>>
  >;
  ideaId: string;
  stake?: "attention" | "money" | "social" | "action";
  onCellClick?: (nat: string, arch: string) => void;
};

export function SegmentGrid({ data, ideaId, stake = "action", onCellClick }: SegmentGridProps) {
  return (
    <div className="rounded-lg border border-zinc-200 bg-white p-4">
      <div className="mb-3 flex items-baseline justify-between">
        <h3 className="text-sm font-semibold uppercase tracking-wide text-zinc-700">
          Segment grid · {ideaId} · {stake}
        </h3>
        <span className="text-xs text-zinc-500">click a cell for sample agents</span>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr>
              <th className="px-2 py-1 text-left font-medium text-zinc-500">nationality \ archetype</th>
              {ARCHETYPES.map((arch) => (
                <th
                  key={arch}
                  className="px-2 py-1 text-right font-medium text-zinc-500"
                  title={arch}
                >
                  {arch.split("_")[0]}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {NATIONALITIES.map((nat) => (
              <tr key={nat} className="border-t border-zinc-100">
                <td className="px-2 py-1 font-medium text-zinc-700" title={nat}>
                  {nat}
                </td>
                {ARCHETYPES.map((arch) => {
                  const score = data[nat]?.[arch]?.[stake]?.[ideaId] ?? 0;
                  return (
                    <td
                      key={arch}
                      className="cursor-pointer px-2 py-1 text-right tabular-nums transition-opacity hover:opacity-70"
                      style={{
                        backgroundColor: color(score),
                        color: score > 0.4 ? "#fff" : "#3f3f46",
                      }}
                      onClick={() => onCellClick?.(nat, arch)}
                    >
                      {score > 0 ? score.toFixed(2) : "·"}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
