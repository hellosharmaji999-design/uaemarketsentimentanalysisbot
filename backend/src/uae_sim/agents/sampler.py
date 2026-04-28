"""Synthetic-population sampler.

Draws agents from the joint distribution suggested by `uae_demographics.yaml`
plus a small set of conditional rules encoding the joint-distribution hints
(e.g. Emiratis live in AD/Sharjah more than Dubai; Western expats cluster
in Dubai; SA working-class skews to Sharjah/Northern Emirates and <5K AED).

The marginal proportions live in YAML so the user can edit them. The
conditional adjustments live here because the YAML format does not encode
conditional probability tables — they are derived from the same hints written
in prose at the top of the demographics file.
"""
from __future__ import annotations

import random
from typing import Iterable

from ..knowledge import KnowledgeBase, load_knowledge
from ..models import (
    Agent,
    BuyerArchetype,
    Emirate,
    IncomeTier,
    Language,
    LanguageProficiency,
    LanguageProfile,
    LanguageSecondary,
    NationalityCluster,
    ResidencyLength,
)


# --- Conditional weights ------------------------------------------------------
# All maps are nationality -> {category_value: weight}. Weights are unnormalised
# and combined multiplicatively with the marginal YAML proportions.

EMIRATE_BIAS: dict[NationalityCluster, dict[Emirate, float]] = {
    NationalityCluster.emirati: {
        Emirate.abu_dhabi: 1.6,
        Emirate.sharjah: 1.4,
        Emirate.dubai: 0.7,
        Emirate.northern_emirates: 1.3,
    },
    NationalityCluster.western_expat: {
        Emirate.dubai: 1.8,
        Emirate.abu_dhabi: 1.2,
        Emirate.sharjah: 0.3,
        Emirate.northern_emirates: 0.2,
    },
    NationalityCluster.south_asian_working_class: {
        Emirate.sharjah: 1.6,
        Emirate.northern_emirates: 1.5,
        Emirate.dubai: 0.9,
        Emirate.abu_dhabi: 0.8,
    },
    NationalityCluster.south_asian_professional: {
        Emirate.dubai: 1.4,
        Emirate.abu_dhabi: 1.1,
        Emirate.sharjah: 0.9,
        Emirate.northern_emirates: 0.6,
    },
    NationalityCluster.filipino_se_asian: {
        Emirate.dubai: 1.4,
        Emirate.abu_dhabi: 1.1,
        Emirate.sharjah: 1.0,
        Emirate.northern_emirates: 0.5,
    },
    NationalityCluster.arab_expat: {
        Emirate.dubai: 1.2,
        Emirate.abu_dhabi: 1.2,
        Emirate.sharjah: 1.0,
        Emirate.northern_emirates: 0.6,
    },
    NationalityCluster.other: {
        Emirate.dubai: 1.0,
        Emirate.abu_dhabi: 1.0,
        Emirate.sharjah: 1.0,
        Emirate.northern_emirates: 1.0,
    },
}

INCOME_BIAS: dict[NationalityCluster, dict[IncomeTier, float]] = {
    NationalityCluster.emirati: {
        IncomeTier.under_5k: 0.1,
        IncomeTier.aed_5_15k: 0.6,
        IncomeTier.aed_15_40k: 1.4,
        IncomeTier.aed_40_80k: 1.6,
        IncomeTier.aed_80k_plus: 1.5,
    },
    NationalityCluster.western_expat: {
        IncomeTier.under_5k: 0.1,
        IncomeTier.aed_5_15k: 0.4,
        IncomeTier.aed_15_40k: 1.4,
        IncomeTier.aed_40_80k: 1.8,
        IncomeTier.aed_80k_plus: 1.6,
    },
    NationalityCluster.south_asian_working_class: {
        IncomeTier.under_5k: 2.2,
        IncomeTier.aed_5_15k: 1.0,
        IncomeTier.aed_15_40k: 0.2,
        IncomeTier.aed_40_80k: 0.05,
        IncomeTier.aed_80k_plus: 0.0,
    },
    NationalityCluster.south_asian_professional: {
        IncomeTier.under_5k: 0.3,
        IncomeTier.aed_5_15k: 1.2,
        IncomeTier.aed_15_40k: 1.6,
        IncomeTier.aed_40_80k: 1.2,
        IncomeTier.aed_80k_plus: 0.7,
    },
    NationalityCluster.filipino_se_asian: {
        IncomeTier.under_5k: 1.4,
        IncomeTier.aed_5_15k: 1.5,
        IncomeTier.aed_15_40k: 0.6,
        IncomeTier.aed_40_80k: 0.2,
        IncomeTier.aed_80k_plus: 0.05,
    },
    NationalityCluster.arab_expat: {
        IncomeTier.under_5k: 0.7,
        IncomeTier.aed_5_15k: 1.2,
        IncomeTier.aed_15_40k: 1.3,
        IncomeTier.aed_40_80k: 0.9,
        IncomeTier.aed_80k_plus: 0.5,
    },
    NationalityCluster.other: {
        IncomeTier.under_5k: 1.0,
        IncomeTier.aed_5_15k: 1.0,
        IncomeTier.aed_15_40k: 1.0,
        IncomeTier.aed_40_80k: 1.0,
        IncomeTier.aed_80k_plus: 1.0,
    },
}

RESIDENCY_BIAS: dict[NationalityCluster, dict[ResidencyLength, float]] = {
    NationalityCluster.emirati: {
        ResidencyLength.under_2y: 0.0,
        ResidencyLength.y2_7: 0.0,
        ResidencyLength.y7_15: 0.0,
        ResidencyLength.y15_plus: 0.0,
        ResidencyLength.emirati: 1.0,  # exclusive
    },
    NationalityCluster.western_expat: {
        ResidencyLength.under_2y: 0.9,
        ResidencyLength.y2_7: 1.4,
        ResidencyLength.y7_15: 1.3,
        ResidencyLength.y15_plus: 0.7,
        ResidencyLength.emirati: 0.0,
    },
    NationalityCluster.south_asian_working_class: {
        ResidencyLength.under_2y: 1.4,
        ResidencyLength.y2_7: 1.4,
        ResidencyLength.y7_15: 0.7,
        ResidencyLength.y15_plus: 0.3,
        ResidencyLength.emirati: 0.0,
    },
    NationalityCluster.south_asian_professional: {
        ResidencyLength.under_2y: 0.7,
        ResidencyLength.y2_7: 1.3,
        ResidencyLength.y7_15: 1.4,
        ResidencyLength.y15_plus: 1.1,
        ResidencyLength.emirati: 0.0,
    },
    NationalityCluster.filipino_se_asian: {
        ResidencyLength.under_2y: 0.9,
        ResidencyLength.y2_7: 1.4,
        ResidencyLength.y7_15: 1.0,
        ResidencyLength.y15_plus: 0.5,
        ResidencyLength.emirati: 0.0,
    },
    NationalityCluster.arab_expat: {
        ResidencyLength.under_2y: 0.7,
        ResidencyLength.y2_7: 1.3,
        ResidencyLength.y7_15: 1.2,
        ResidencyLength.y15_plus: 0.9,
        ResidencyLength.emirati: 0.0,
    },
    NationalityCluster.other: {
        ResidencyLength.under_2y: 1.0,
        ResidencyLength.y2_7: 1.0,
        ResidencyLength.y7_15: 1.0,
        ResidencyLength.y15_plus: 0.5,
        ResidencyLength.emirati: 0.0,
    },
}

# Plausible primary-language pools per nationality. First element is the modal
# default; weights bias toward it.
PRIMARY_LANGUAGE: dict[NationalityCluster, list[tuple[Language, float]]] = {
    NationalityCluster.emirati: [
        (Language.arabic_khaleeji, 0.85),
        (Language.english, 0.15),
    ],
    NationalityCluster.western_expat: [
        (Language.english, 0.97),
        (Language.arabic_levantine_egyptian, 0.03),
    ],
    NationalityCluster.arab_expat: [
        (Language.arabic_levantine_egyptian, 0.7),
        (Language.arabic_khaleeji, 0.15),
        (Language.english, 0.15),
    ],
    NationalityCluster.south_asian_professional: [
        (Language.hindi_urdu, 0.55),
        (Language.malayalam, 0.15),
        (Language.english, 0.30),
    ],
    NationalityCluster.south_asian_working_class: [
        (Language.hindi_urdu, 0.55),
        (Language.malayalam, 0.30),
        (Language.english, 0.05),
        (Language.tagalog, 0.0),
    ],
    NationalityCluster.filipino_se_asian: [
        (Language.tagalog, 0.85),
        (Language.english, 0.15),
    ],
    NationalityCluster.other: [
        (Language.english, 0.85),
        (Language.arabic_levantine_egyptian, 0.10),
        (Language.hindi_urdu, 0.05),
    ],
}


def _weighted_choice(rng: random.Random, items: dict, base: dict[str, float] | None = None) -> object:
    """Sample one key from ``items`` using its values as weights.

    If ``base`` (mapping enum-value-string -> base proportion) is given, the
    final weight is items[k] * base[k.value].
    """
    keys: list = []
    weights: list[float] = []
    for k, w in items.items():
        if w <= 0:
            continue
        weight = float(w)
        if base is not None:
            key_str = k.value if hasattr(k, "value") else str(k)
            weight *= float(base.get(key_str, 0.0))
        if weight <= 0:
            continue
        keys.append(k)
        weights.append(weight)
    return rng.choices(keys, weights=weights, k=1)[0]


def _pick_primary_language(rng: random.Random, nat: NationalityCluster) -> Language:
    options = PRIMARY_LANGUAGE[nat]
    langs, weights = zip(*options)
    return rng.choices(list(langs), weights=list(weights), k=1)[0]


def _pick_secondaries(
    rng: random.Random, nat: NationalityCluster, primary: Language
) -> list[LanguageSecondary]:
    """Most agents speak conversational English unless that's already primary."""
    secondaries: list[LanguageSecondary] = []
    if primary != Language.english:
        proficiency = (
            LanguageProficiency.fluent
            if nat in {NationalityCluster.south_asian_professional, NationalityCluster.western_expat, NationalityCluster.emirati, NationalityCluster.filipino_se_asian}
            else rng.choices(
                [LanguageProficiency.conversational, LanguageProficiency.basic],
                weights=[0.6, 0.4],
                k=1,
            )[0]
        )
        secondaries.append(LanguageSecondary(language=Language.english, proficiency=proficiency))

    # 25% chance of a second secondary from the cluster's other plausible language
    if rng.random() < 0.25:
        pool = [lang for lang, _ in PRIMARY_LANGUAGE[nat] if lang != primary and lang != Language.english]
        if pool:
            second = rng.choice(pool)
            if all(s.language != second for s in secondaries):
                secondaries.append(
                    LanguageSecondary(language=second, proficiency=LanguageProficiency.basic)
                )

    return secondaries[:2]


def _archetype_weights(nat: NationalityCluster) -> dict[BuyerArchetype, float]:
    """Soft prior over archetypes per nationality.

    These weights reflect the broad rule-of-thumb that everyone needs motor
    cover; mandatory health is universal for expats; self-paid health and
    life/savings skew higher-income; specialty is rare; home contents low.
    """
    base = {
        BuyerArchetype.mandatory_motor: 1.0,
        BuyerArchetype.mandatory_health: 0.9,
        BuyerArchetype.self_paid_health: 0.4,
        BuyerArchetype.life_savings: 0.4,
        BuyerArchetype.home_contents: 0.25,
        BuyerArchetype.specialty: 0.1,
    }
    if nat == NationalityCluster.emirati:
        base[BuyerArchetype.mandatory_health] = 0.4  # citizens have Thiqa/Daman, less salient
        base[BuyerArchetype.specialty] = 0.4
        base[BuyerArchetype.life_savings] = 0.7
    if nat == NationalityCluster.western_expat:
        base[BuyerArchetype.life_savings] = 0.9
        base[BuyerArchetype.home_contents] = 0.6
    if nat == NationalityCluster.south_asian_working_class:
        base[BuyerArchetype.self_paid_health] = 0.05
        base[BuyerArchetype.life_savings] = 0.1
        base[BuyerArchetype.home_contents] = 0.05
        base[BuyerArchetype.specialty] = 0.0
    if nat == NationalityCluster.filipino_se_asian:
        base[BuyerArchetype.life_savings] = 0.6
        base[BuyerArchetype.home_contents] = 0.2
    if nat == NationalityCluster.south_asian_professional:
        base[BuyerArchetype.life_savings] = 0.8
    return base


def sample_agents(n: int = 200, seed: int | None = None, kb: KnowledgeBase | None = None) -> list[Agent]:
    """Draw ``n`` agents from the joint distribution.

    ``seed`` makes a run reproducible (recommended for spot-checking
    distributions).
    """
    rng = random.Random(seed)
    knowledge = kb or load_knowledge()
    demo = knowledge.demographics

    agents: list[Agent] = []
    for _ in range(n):
        # 1. nationality from the marginal proportions
        nat_pool = list(demo.nationality_proportions.keys())
        nat_weights = [demo.nationality_proportions[k] for k in nat_pool]
        nat_str = rng.choices(nat_pool, weights=nat_weights, k=1)[0]
        nationality = NationalityCluster(nat_str)

        # 2. emirate, conditional on nationality
        emirate = _weighted_choice(
            rng,
            EMIRATE_BIAS[nationality],
            base=demo.emirate_proportions,
        )

        # 3. income tier, conditional on nationality
        income = _weighted_choice(
            rng,
            INCOME_BIAS[nationality],
            base=demo.income_tier_proportions,
        )

        # 4. residency length
        residency = _weighted_choice(rng, RESIDENCY_BIAS[nationality])

        # 5. archetype
        archetype = _weighted_choice(rng, _archetype_weights(nationality))

        # 6. language profile
        primary = _pick_primary_language(rng, nationality)
        secondaries = _pick_secondaries(rng, nationality, primary)
        language_profile = LanguageProfile(primary=primary, secondaries=secondaries)

        agents.append(
            Agent(
                archetype=archetype,
                nationality=nationality,
                income_tier=income,
                emirate=emirate,
                residency=residency,
                language_profile=language_profile,
            )
        )
    return agents


def distribution_summary(agents: Iterable[Agent]) -> dict[str, dict[str, int]]:
    """Group counts by each demographic dimension. Useful for spot-checks."""
    out: dict[str, dict[str, int]] = {
        "nationality": {},
        "emirate": {},
        "income_tier": {},
        "residency": {},
        "archetype": {},
        "primary_language": {},
    }
    for a in agents:
        out["nationality"][a.nationality.value] = out["nationality"].get(a.nationality.value, 0) + 1
        out["emirate"][a.emirate.value] = out["emirate"].get(a.emirate.value, 0) + 1
        out["income_tier"][a.income_tier.value] = out["income_tier"].get(a.income_tier.value, 0) + 1
        out["residency"][a.residency.value] = out["residency"].get(a.residency.value, 0) + 1
        out["archetype"][a.archetype.value] = out["archetype"].get(a.archetype.value, 0) + 1
        prim = a.language_profile.primary.value
        out["primary_language"][prim] = out["primary_language"].get(prim, 0) + 1
    return out
