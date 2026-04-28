"""Static UAE knowledge base.

Loads the four authored YAML files (`uae_demographics`,
`insurance_buyer_archetypes`, `language_groups`, `nationality_clusters`) into
typed Pydantic models exposed via :func:`load_knowledge`.

The knowledge files are domain-authored with explicit ``confidence`` markers
and ``review_notes`` blocks — see the YAML headers for what most needs human
review.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

KNOWLEDGE_DIR = Path(__file__).parent


# --- typed views over the YAML files -----------------------------------------


class DemographicsKnowledge(BaseModel):
    confidence: str = "medium"
    nationality_proportions: dict[str, float]
    emirate_proportions: dict[str, float]
    income_tier_proportions: dict[str, float]
    joint_distribution_hints: list[str] = Field(default_factory=list)
    review_notes: list[str] = Field(default_factory=list)


class ArchetypeKnowledge(BaseModel):
    name: str
    description: str
    typical_demographic_skew: str
    decision_drivers: list[str] = Field(default_factory=list)
    common_objections: list[str] = Field(default_factory=list)
    channel_preferences: list[str] = Field(default_factory=list)
    average_research_depth: str
    who_they_trust: list[str] = Field(default_factory=list)
    confidence: str = "medium"


class LanguageKnowledge(BaseModel):
    name: str
    cultural_register: str
    typical_demographic_overlap: list[str] = Field(default_factory=list)
    media_consumption: list[str] = Field(default_factory=list)
    influencer_receptivity: str
    untranslatable: list[str] = Field(default_factory=list)
    confidence: str = "medium"


class NationalityKnowledge(BaseModel):
    name: str
    typical_insurance_behavior: str
    public_sharing_comfort: str
    preferred_decision_channels: list[str] = Field(default_factory=list)
    cultural_sensitivities: list[str] = Field(default_factory=list)
    intra_cluster_variation: str
    confidence: str = "medium"


class KnowledgeBase(BaseModel):
    demographics: DemographicsKnowledge
    archetypes: dict[str, ArchetypeKnowledge]
    languages: dict[str, LanguageKnowledge]
    nationalities: dict[str, NationalityKnowledge]


# --- loader ------------------------------------------------------------------


def _load_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


@lru_cache(maxsize=1)
def load_knowledge(knowledge_dir: Path | None = None) -> KnowledgeBase:
    """Read all YAML files and return a typed KnowledgeBase.

    Memoised — re-reads only if the dir argument changes.
    """
    base = Path(knowledge_dir) if knowledge_dir is not None else KNOWLEDGE_DIR

    demo_doc = _load_yaml(base / "uae_demographics.yaml")
    arch_doc = _load_yaml(base / "insurance_buyer_archetypes.yaml")
    lang_doc = _load_yaml(base / "language_groups.yaml")
    nat_doc = _load_yaml(base / "nationality_clusters.yaml")

    demographics = DemographicsKnowledge(**demo_doc)
    archetypes = {k: ArchetypeKnowledge(**v) for k, v in arch_doc["archetypes"].items()}
    languages = {k: LanguageKnowledge(**v) for k, v in lang_doc["languages"].items()}
    nationalities = {k: NationalityKnowledge(**v) for k, v in nat_doc["clusters"].items()}

    return KnowledgeBase(
        demographics=demographics,
        archetypes=archetypes,
        languages=languages,
        nationalities=nationalities,
    )


__all__ = [
    "KnowledgeBase",
    "DemographicsKnowledge",
    "ArchetypeKnowledge",
    "LanguageKnowledge",
    "NationalityKnowledge",
    "load_knowledge",
    "KNOWLEDGE_DIR",
]
