export default function SettingsPage() {
  return (
    <div className="page narrow">
      <div className="eyebrow">Settings</div>
      <h1 style={{ fontSize: 36, fontWeight: 600, letterSpacing: "-0.02em", marginTop: 8 }}>
        Settings
      </h1>
      <p style={{ fontSize: 15, color: "var(--ink-2)", marginTop: 8, maxWidth: 640 }}>
        Workspace preferences will live here. View preferences (theme, layout, heatmap and map
        styles) are available now via the gear icon in the topbar.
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
