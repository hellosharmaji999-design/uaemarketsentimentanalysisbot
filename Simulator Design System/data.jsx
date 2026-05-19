// data.jsx — placeholder/demo data shapes that mirror the API schemas.
// Visual design only; Claude Code will replace these with real wiring.

const NATIONALITIES = [
  { id: "emirati", label: "Emirati" },
  { id: "western_expat", label: "Western expat" },
  { id: "arab_expat", label: "Arab expat" },
  { id: "south_asian_professional", label: "S. Asian professional" },
  { id: "south_asian_working_class", label: "S. Asian working-class" },
  { id: "filipino_se_asian", label: "Filipino / SE Asian" },
  { id: "other", label: "Other" },
];

const ARCHETYPES = [
  { id: "mandatory_motor", label: "Motor" },
  { id: "mandatory_health", label: "Health (mand.)" },
  { id: "self_paid_health", label: "Health (self)" },
  { id: "life_savings", label: "Life / savings" },
  { id: "home_contents", label: "Home contents" },
  { id: "specialty", label: "Specialty" },
];

const LANGUAGES = [
  "english", "arabic_khaleeji", "arabic_levantine_egyptian",
  "hindi_urdu", "malayalam", "tagalog",
];

const STAKES = ["attention", "money", "social", "action"];

const PRESETS = [
  { label: "Pet + Mercedes", text: "Share your pet on Instagram with #InsuredAndLoved to win a Mercedes." },
  { label: "Cash credit",    text: "Get 100 AED supermarket credit when you renew your home contents policy this month." },
  { label: "Claim stories",  text: "Read three real-customer claim stories from Sharjah families on our site, then chat with a broker on WhatsApp in Arabic or English." },
];

// Deterministic pseudo-random for stable layout
function rng(seed) {
  let s = seed | 0 || 1;
  return () => { s = (s * 1664525 + 1013904223) | 0; return ((s >>> 0) % 10000) / 10000; };
}

const RANKED = [
  { rank: 1, idea_id: "idea_03", score: 0.78, headline: "WhatsApp claim-stories in Arabic + English",
    text: "Three real Sharjah families share their motor-claim recovery on a microsite, with a broker WhatsApp handoff in the user's preferred language." },
  { rank: 2, idea_id: "idea_07", score: 0.71, headline: "100 AED grocery credit on renewal",
    text: "Cash-back style supermarket credit applied at renewal — proof-of-value in the channel households already use weekly." },
  { rank: 3, idea_id: "idea_12", score: 0.62, headline: "Workshop network proof-of-cover card",
    text: "Printable wallet card listing the 40 nearest approved workshops in the Northern Emirates — useful before the sale, not just after." },
  { rank: 4, idea_id: "idea_05", score: 0.54, headline: "Family-plan referral with Tagalog support" },
  { rank: 5, idea_id: "idea_18", score: 0.41, headline: "Pet + Mercedes giveaway" },
];

const RUNS_LIST = [
  { id: "run_a3f29c81bd", brief: "WhatsApp claim-stories microsite — Sharjah & N. Emirates", status: "complete", validation: "valid", cost: 0.4823, created: "2026-04-30 14:22", mode: "generate" },
  { id: "run_91d0e7244a", brief: "100 AED grocery credit at renewal", status: "complete", validation: "valid", cost: 0.3911, created: "2026-04-30 11:08", mode: "reaction" },
  { id: "run_57b4ca8016", brief: "Pet + Mercedes giveaway",            status: "running",  validation: "—",     cost: 0.2104, created: "2026-04-30 10:51", mode: "reaction" },
  { id: "run_22ee01ff43", brief: "Family-plan referral, Tagalog WhatsApp", status: "complete", validation: "soft", cost: 0.4400, created: "2026-04-29 18:17", mode: "reaction" },
  { id: "run_b80a31cc55", brief: "Workshop coverage card for Ajman / RAK", status: "complete", validation: "valid", cost: 0.5142, created: "2026-04-29 16:02", mode: "generate" },
  { id: "run_44119aa8fe", brief: "Boardroom video — fleet sales",      status: "failed",   validation: "—",     cost: 0.1810, created: "2026-04-29 09:40", mode: "reaction" },
  { id: "run_7fbe11d300", brief: "Eid Al-Adha multi-policy bundle",    status: "complete", validation: "valid", cost: 0.6331, created: "2026-04-28 21:09", mode: "generate" },
  { id: "run_ef9a720c12", brief: "Tier-1 hospital network expansion",  status: "complete", validation: "valid", cost: 0.4015, created: "2026-04-28 14:47", mode: "reaction" },
];

const EMIRATES = [
  { id: "abu_dhabi", label: "Abu Dhabi", short: "AD" },
  { id: "dubai", label: "Dubai", short: "DXB" },
  { id: "sharjah", label: "Sharjah", short: "SHJ" },
  { id: "ajman", label: "Ajman", short: "AJM" },
  { id: "umm_al_quwain", label: "Umm Al Quwain", short: "UAQ" },
  { id: "ras_al_khaimah", label: "Ras Al Khaimah", short: "RAK" },
  { id: "fujairah", label: "Fujairah", short: "FUJ" },
];

const KEY_INSIGHTS = [
  "Trust earned in-language compounds: when the broker handoff is offered in Hindi/Urdu or Tagalog, action-stake conversion roughly doubles in S. Asian working-class and Filipino segments.",
  "Cash-equivalent credit beats sweepstakes by ~3× on the action stake. The Mercedes giveaway dominates the social stake but barely moves money or action.",
  "Sharjah & the Northern Emirates over-index on WhatsApp recovery stories — they read as practical, not promotional.",
  "Emirati segments react coolly to overt discounting; signal value (workshop network, claim turnaround) earns more attention than price plays.",
];

const WATCH_OUTS = [
  "Sweepstakes mechanics may trigger UAE Central Bank promotional-marketing review — confirm draw-permit pathway before launch.",
  "Tagalog and Malayalam coverage is thinner than synthetic share suggests — recruit human reviewers before rollout.",
  "WhatsApp broker handoffs raise PII handling questions — align with the data-protection officer.",
];

window.SIM = {
  NATIONALITIES, ARCHETYPES, LANGUAGES, STAKES, PRESETS,
  RANKED, RUNS_LIST, EMIRATES, KEY_INSIGHTS, WATCH_OUTS, rng,
};
