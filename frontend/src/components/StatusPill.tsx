export type StatusKind =
  | "complete"
  | "running"
  | "failed"
  | "queued"
  | "valid"
  | "soft"
  | "pending"
  | string;

const MAP: Record<string, { cls: string; label: string }> = {
  complete: { cls: "live", label: "Complete" },
  running: { cls: "run", label: "Running" },
  failed: { cls: "fail", label: "Failed" },
  queued: { cls: "warn", label: "Queued" },
  pending: { cls: "warn", label: "Pending" },
  valid: { cls: "live", label: "Valid" },
  soft: { cls: "warn", label: "Soft fail" },
  unverified: { cls: "", label: "Unverified" },
};

export function StatusPill({ status }: { status: StatusKind }) {
  const m = MAP[status] || { cls: "", label: status };
  return (
    <span className={`pill ${m.cls}`}>
      <span className="dot" />
      {m.label}
    </span>
  );
}
