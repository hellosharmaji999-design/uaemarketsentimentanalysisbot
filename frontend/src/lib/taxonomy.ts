// Display labels and ordering for the canonical enum values used by the engine.

export const NATIONALITIES: { id: string; label: string }[] = [
  { id: "emirati", label: "Emirati" },
  { id: "western_expat", label: "Western expat" },
  { id: "arab_expat", label: "Arab expat" },
  { id: "south_asian_professional", label: "S. Asian professional" },
  { id: "south_asian_working_class", label: "S. Asian working-class" },
  { id: "filipino_se_asian", label: "Filipino / SE Asian" },
  { id: "other", label: "Other" },
];

export const ARCHETYPES: { id: string; label: string }[] = [
  { id: "mandatory_motor", label: "Motor" },
  { id: "mandatory_health", label: "Health (mand.)" },
  { id: "self_paid_health", label: "Health (self)" },
  { id: "life_savings", label: "Life / savings" },
  { id: "home_contents", label: "Home contents" },
  { id: "specialty", label: "Specialty" },
];

export const STAKES = ["attention", "money", "social", "action"] as const;
export type Stake = (typeof STAKES)[number];

export const EMIRATES: { id: string; label: string; short: string }[] = [
  { id: "abu_dhabi", label: "Abu Dhabi", short: "AD" },
  { id: "dubai", label: "Dubai", short: "DXB" },
  { id: "sharjah", label: "Sharjah", short: "SHJ" },
  { id: "northern_emirates", label: "Northern Emirates", short: "NE" },
];

// Stylized polygon paths for the four-region UAE map (NE = Ajman/UAQ/RAK/Fujairah).
export const EMIRATE_POLYGONS: { id: string; label: string; d: string; lx: number; ly: number }[] = [
  {
    id: "abu_dhabi",
    label: "Abu Dhabi",
    d: "M 20 200 L 20 300 L 360 300 L 380 240 L 360 200 L 300 175 L 230 165 L 170 150 L 110 175 Z",
    lx: 180,
    ly: 250,
  },
  {
    id: "dubai",
    label: "Dubai",
    d: "M 230 165 L 300 175 L 360 200 L 320 145 L 285 135 L 250 145 Z",
    lx: 285,
    ly: 165,
  },
  {
    id: "sharjah",
    label: "Sharjah",
    d: "M 250 145 L 285 135 L 320 145 L 355 110 L 360 80 L 330 60 L 300 75 L 285 95 Z",
    lx: 310,
    ly: 105,
  },
  {
    id: "northern_emirates",
    label: "Northern Emirates",
    d: "M 300 75 L 330 60 L 360 80 L 400 50 L 410 25 L 380 5 L 340 5 L 310 35 Z",
    lx: 365,
    ly: 35,
  },
];

export const SENT_RAMP = [
  "--sent-1",
  "--sent-2",
  "--sent-3",
  "--sent-4",
  "--sent-5",
  "--sent-6",
  "--sent-7",
];

export function colorForScore(v: number): string {
  if (v < 0.04) return "var(--surface-2)";
  const idx = Math.min(6, Math.floor(v * 7));
  return `var(${SENT_RAMP[idx]})`;
}

export function nationalityLabel(id: string): string {
  return NATIONALITIES.find((n) => n.id === id)?.label ?? id;
}
export function archetypeLabel(id: string): string {
  return ARCHETYPES.find((a) => a.id === id)?.label ?? id;
}
export function emirateLabel(id: string): string {
  return EMIRATES.find((e) => e.id === id)?.label ?? id;
}
