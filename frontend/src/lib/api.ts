export const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type AgentSummary = {
  total: number;
  by_nationality: Record<string, number>;
  by_archetype: Record<string, number>;
  by_emirate: Record<string, number>;
  by_income: Record<string, number>;
  by_primary_language: Record<string, number>;
  use_real_llm: boolean;
};

export type RunListItem = {
  id: string;
  status: string;
  validation_status: string;
  created_at: string;
  completed_at: string | null;
  total_cost_usd: number;
  idea: string | null;
};

export type RunEvent = {
  stage: string;
  event_type: string;
  payload: Record<string, unknown>;
  ts: string;
};

export type RunDetail = {
  id: string;
  brief: Record<string, unknown>;
  status: string;
  validation_status: string;
  created_at: string;
  completed_at: string | null;
  total_cost_usd: number;
  events: RunEvent[];
};

export type AgentDetail = {
  id: string;
  archetype: string;
  nationality: string;
  income_tier: string;
  emirate: string;
  residency: string;
  primary_language: string;
  secondary_languages: { language: string; proficiency: string }[];
  narrative: string;
  behavioral_notes: string;
  created_at: string;
};

export type AgentListItem = {
  id: string;
  nationality: string;
  archetype: string;
  emirate: string;
  income_tier: string;
  primary_language: string;
};

export type SegmentRow = { nationality: string; archetype: string; count: number };

export type FullRunStarted = { run_id: string; status: string; mode: string };

export type RankedIdea = {
  idea_id: string;
  rank: number;
  score: number;
  headline: string;
  text: string;
  strengths: string[];
  risks: string[];
};

export type FullReport = {
  run_id: string;
  mode: string;
  duration_s: number;
  total_cost_usd: number;
  ideas: { id: string; text: string }[];
  generated_pool: { id: string; text: string; angle?: string; rationale?: string }[];
  ranked_ideas: RankedIdea[];
  segment_heatmap: Record<string, unknown>;
  key_insights: string[];
  confidence: string;
  watch_outs: string[];
  markdown_report: string;
  markdown_path: string;
  stage_costs: Record<string, number>;
};

export type Stage3Payload = {
  ideas: { id: string; text: string }[];
  rankings: Record<string, Record<string, number>>;
  by_nationality: Record<string, Record<string, Record<string, number>>>;
  by_archetype: Record<string, Record<string, Record<string, number>>>;
  by_emirate: Record<string, Record<string, Record<string, number>>>;
  by_nationality_archetype: Record<
    string,
    Record<string, Record<string, Record<string, number>>>
  >;
  segment_voter_counts: Record<string, Record<string, number>>;
};

async function get<T>(path: string): Promise<T> {
  const r = await fetch(`${API_BASE}${path}`);
  if (!r.ok) throw new Error(`GET ${path} -> HTTP ${r.status}`);
  return r.json();
}

export const api = {
  async health() {
    return get<{ ok: boolean; use_real_llm: boolean }>("/api/health");
  },
  async agentsSummary() {
    return get<AgentSummary>("/api/agents/summary");
  },
  async agentSegments() {
    return get<SegmentRow[]>("/api/agents/segments");
  },
  async listAgents(filter: {
    nationality?: string;
    archetype?: string;
    emirate?: string;
    limit?: number;
  } = {}) {
    const qp = new URLSearchParams();
    if (filter.nationality) qp.set("nationality", filter.nationality);
    if (filter.archetype) qp.set("archetype", filter.archetype);
    if (filter.emirate) qp.set("emirate", filter.emirate);
    if (filter.limit) qp.set("limit", String(filter.limit));
    return get<AgentListItem[]>(`/api/agents?${qp.toString()}`);
  },
  async getAgent(id: string) {
    return get<AgentDetail>(`/api/agents/${id}`);
  },
  async listRuns(limit = 50) {
    return get<RunListItem[]>(`/api/runs?limit=${limit}`);
  },
  async getRun(id: string) {
    return get<RunDetail>(`/api/runs/${id}`);
  },
  async startFull(body: Record<string, unknown>) {
    const r = await fetch(`${API_BASE}/api/runs/full`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!r.ok) throw new Error(`POST /api/runs/full -> HTTP ${r.status}: ${await r.text()}`);
    return (await r.json()) as FullRunStarted;
  },
};
