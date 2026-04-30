"""Domain Pydantic models and enums.

These are the typed contracts shared across the agent layer, pipeline stages,
DB persistence, and the API. Stage-output models are stubbed here and filled
in later steps as needed.
"""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator, model_validator


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _new_id() -> str:
    return uuid4().hex


# --- Enums --------------------------------------------------------------------


class Language(str, Enum):
    english = "english"
    arabic_khaleeji = "arabic_khaleeji"
    arabic_levantine_egyptian = "arabic_levantine_egyptian"
    hindi_urdu = "hindi_urdu"
    malayalam = "malayalam"
    tagalog = "tagalog"


class LanguageProficiency(str, Enum):
    native = "native"
    fluent = "fluent"
    conversational = "conversational"
    basic = "basic"


class BuyerArchetype(str, Enum):
    mandatory_motor = "mandatory_motor"
    mandatory_health = "mandatory_health"
    self_paid_health = "self_paid_health"
    life_savings = "life_savings"
    home_contents = "home_contents"
    specialty = "specialty"


class NationalityCluster(str, Enum):
    emirati = "emirati"
    western_expat = "western_expat"
    arab_expat = "arab_expat"
    south_asian_professional = "south_asian_professional"
    south_asian_working_class = "south_asian_working_class"
    filipino_se_asian = "filipino_se_asian"
    other = "other"


class IncomeTier(str, Enum):
    under_5k = "under_5k"
    aed_5_15k = "aed_5_15k"
    aed_15_40k = "aed_15_40k"
    aed_40_80k = "aed_40_80k"
    aed_80k_plus = "aed_80k_plus"


class Emirate(str, Enum):
    dubai = "dubai"
    abu_dhabi = "abu_dhabi"
    sharjah = "sharjah"
    northern_emirates = "northern_emirates"


class ResidencyLength(str, Enum):
    under_2y = "under_2y"
    y2_7 = "y2_7"
    y7_15 = "y7_15"
    y15_plus = "y15_plus"
    emirati = "emirati"


class RunMode(str, Enum):
    reaction = "reaction"
    generate = "generate"


class RunStatus(str, Enum):
    pending = "pending"
    running = "running"
    complete = "complete"
    failed = "failed"


class ValidationStatus(str, Enum):
    """Whether a run's predictions have been checked against real-world outcomes."""

    unverified = "unverified"
    partially_verified = "partially_verified"
    verified = "verified"


# --- Language profile ---------------------------------------------------------


class LanguageSecondary(BaseModel):
    language: Language
    proficiency: LanguageProficiency


class LanguageProfile(BaseModel):
    primary: Language
    secondaries: list[LanguageSecondary] = Field(default_factory=list)

    @field_validator("secondaries")
    @classmethod
    def _max_two_secondaries(cls, v: list[LanguageSecondary]) -> list[LanguageSecondary]:
        if len(v) > 2:
            raise ValueError("LanguageProfile.secondaries must have at most 2 entries")
        return v


# --- Agent --------------------------------------------------------------------


class Agent(BaseModel):
    id: str = Field(default_factory=_new_id)
    archetype: BuyerArchetype
    nationality: NationalityCluster
    income_tier: IncomeTier
    emirate: Emirate
    residency: ResidencyLength
    language_profile: LanguageProfile
    narrative: str = ""
    behavioral_notes: str = ""
    created_at: datetime = Field(default_factory=_utcnow)


# --- Brief / Run --------------------------------------------------------------


class CommunityFilters(BaseModel):
    """Constraint spec used to sample agents from the joint distribution.

    Empty / None fields are interpreted as 'leave random' — sampling falls
    back to the natural marginal/conditional weights for that dimension.
    Filled list fields constrain sampling to the listed values.
    """

    nationality_clusters: list[NationalityCluster] | None = None
    emirates: list[Emirate] | None = None
    income_tiers: list[IncomeTier] | None = None
    residency_lengths: list[ResidencyLength] | None = None
    buyer_archetypes: list[BuyerArchetype] | None = None
    primary_languages: list[Language] | None = None
    # Fields kept for forward-compat with future Agent attrs. Today the Agent
    # model doesn't carry age/gender, so these are accepted for storage in the
    # community spec but ignored by the sampler. Once the Agent model gains
    # those fields the sampler can start enforcing them without a migration.
    age_min: int | None = None
    age_max: int | None = None
    gender: str | None = None


class Community(BaseModel):
    id: str = Field(default_factory=_new_id)
    name: str
    description: str | None = None
    is_default: bool = False
    filters: CommunityFilters = Field(default_factory=CommunityFilters)
    target_size: int = 200
    random_fields: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)


class Brief(BaseModel):
    mode: RunMode
    campaign_text: str | None = None
    goal_text: str | None = None
    target_segments: list[str] | None = None
    language_constraints: list[Language] | None = None
    brand_context: str | None = None
    community_id: str | None = None  # None => default community resolved at run start

    @model_validator(mode="after")
    def _check_mode_fields(self) -> "Brief":
        if self.mode == RunMode.reaction and not self.campaign_text:
            raise ValueError("reaction mode requires campaign_text")
        if self.mode == RunMode.generate and not self.goal_text:
            raise ValueError("generate mode requires goal_text")
        return self


class WorldState(BaseModel):
    current_news_summary: str = ""
    cultural_moment: str = ""
    category_signals: list[str] = Field(default_factory=list)
    recent_competitor_activity: list[str] = Field(default_factory=list)
    fetched_at: datetime | None = None


class AgentReaction(BaseModel):
    agent_id: str
    idea_id: str
    reaction_text: str
    sentiment_score: float = Field(ge=-1.0, le=1.0)
    action_likelihood: float = Field(ge=0.0, le=1.0)
    segment_tags: list[str] = Field(default_factory=list)


# --- Stage output stubs (fields filled progressively in later steps) ---------


class GeneratedIdea(BaseModel):
    id: str = Field(default_factory=_new_id)
    text: str
    rationale: str = ""


class AdversarialResult(BaseModel):
    idea_id: str
    survival_count: int = 0
    total_critics: int = 0
    objections: list[str] = Field(default_factory=list)
    cultural_flags: list[str] = Field(default_factory=list)


class StakesResult(BaseModel):
    # idea_id -> stake_type -> score
    idea_rankings: dict[str, dict[str, float]] = Field(default_factory=dict)


class EquilibriumResult(BaseModel):
    # idea_id -> per-round summary dicts
    idea_trajectories: dict[str, list[dict]] = Field(default_factory=dict)


class SynthesisReport(BaseModel):
    ranked_ideas: list[dict] = Field(default_factory=list)
    segment_heatmap: dict = Field(default_factory=dict)
    key_insights: list[str] = Field(default_factory=list)
    confidence: str = ""
    watch_outs: list[str] = Field(default_factory=list)
    markdown_report: str = ""


class Run(BaseModel):
    id: str = Field(default_factory=_new_id)
    brief: Brief
    community_id: str = ""  # always populated at run start (resolved to default if blank)
    status: RunStatus = RunStatus.pending
    validation_status: ValidationStatus = ValidationStatus.unverified
    created_at: datetime = Field(default_factory=_utcnow)
    completed_at: datetime | None = None
    total_cost_usd: float = 0.0
    stage_outputs: dict[str, dict] = Field(default_factory=dict)


class RealOutcome(BaseModel):
    """User-logged real-world outcome against a past run/idea prediction."""

    run_id: str
    idea_id: str
    outcome_json: dict = Field(default_factory=dict)
    recorded_at: datetime = Field(default_factory=_utcnow)
