export default function ReportsPage() {
  return <ComingSoon title="Reports" sub="Aggregated cross-run analytics — coming soon." />;
}

function ComingSoon({ title, sub }: { title: string; sub: string }) {
  return (
    <div className="page narrow">
      <div className="eyebrow">{title}</div>
      <h1 style={{ fontSize: 36, fontWeight: 600, letterSpacing: "-0.02em", marginTop: 8 }}>
        {title}
      </h1>
      <p style={{ fontSize: 15, color: "var(--ink-2)", marginTop: 8, maxWidth: 640 }}>
        {sub}
      </p>
      <div
        className="card"
        style={{
          marginTop: 28,
          padding: 40,
          textAlign: "center",
          color: "var(--ink-3)",
          background: "var(--surface-2)",
        }}
      >
        — empty —
      </div>
    </div>
  );
}
