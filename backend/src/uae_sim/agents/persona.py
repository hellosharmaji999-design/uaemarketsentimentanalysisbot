"""Persona rendering — turn a structured Agent into a 200-300 word narrative.

Uses Sonnet (or the mock LLM, depending on ``settings.use_real_llm``) with
the prompt template at ``prompts/persona.yaml``.
"""
from __future__ import annotations

from ..knowledge import KnowledgeBase, load_knowledge
from ..llm import LLMResponse, llm
from ..models import Agent
from ..prompts import load_prompt


def _format_user(agent: Agent, kb: KnowledgeBase) -> str:
    template_doc = load_prompt("persona")
    nat = kb.nationalities[agent.nationality.value]
    arch = kb.archetypes[agent.archetype.value]
    lang = kb.languages[agent.language_profile.primary.value]

    secondaries = (
        ", ".join(
            f"{s.language.value} ({s.proficiency.value})" for s in agent.language_profile.secondaries
        )
        or "none"
    )

    nationality_context = (
        f"- Behaviour: {nat.typical_insurance_behavior}\n"
        f"  - Public-sharing comfort: {nat.public_sharing_comfort}\n"
        f"  - Sensitivities: {'; '.join(nat.cultural_sensitivities)}\n"
        f"  - Intra-cluster variation: {nat.intra_cluster_variation}"
    )
    archetype_context = (
        f"- {arch.description}\n"
        f"  - Decision drivers: {'; '.join(arch.decision_drivers)}\n"
        f"  - Common objections: {'; '.join(arch.common_objections)}"
    )
    language_context = (
        f"- Register: {lang.cultural_register}\n"
        f"  - Untranslatables: {'; '.join(lang.untranslatable)}"
    )

    return template_doc["user_template"].format(
        agent_id=agent.id,
        nationality=agent.nationality.value,
        nationality_name=nat.name,
        emirate=agent.emirate.value,
        income_tier=agent.income_tier.value,
        residency=agent.residency.value,
        archetype=agent.archetype.value,
        archetype_name=arch.name,
        primary_language=agent.language_profile.primary.value,
        secondary_languages=secondaries,
        nationality_context=nationality_context,
        archetype_context=archetype_context,
        language_context=language_context,
    )


async def render_persona(agent: Agent, kb: KnowledgeBase | None = None) -> LLMResponse:
    knowledge = kb or load_knowledge()
    template_doc = load_prompt("persona")
    user_msg = _format_user(agent, knowledge)
    response = await llm.call_sonnet(
        messages=[{"role": "user", "content": user_msg}],
        max_tokens=int(template_doc.get("max_tokens", 800)),
        system=template_doc["system"],
    )
    return response
