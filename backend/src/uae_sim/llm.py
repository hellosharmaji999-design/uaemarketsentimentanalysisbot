"""Anthropic LLM client wrapper.

Behaviour:
- ``settings.use_real_llm == False`` (default): returns deterministic-but-varied
  mock responses. Zero API cost. Safe for development and CI.
- ``settings.use_real_llm == True``: real Anthropic API calls with retry,
  timeout, concurrency caps, and per-call logging.

Every call (real or mock) is logged to ``backend/data/llm.log`` with model,
input/output token counts, USD cost estimate, and duration.

Models:
- Sonnet for orchestration / reasoning-heavy steps  -> ``claude-sonnet-4-5``
- Haiku for high-volume bounded tasks               -> ``claude-haiku-4-5``
- Web-search-enabled wrapper lands in Step 9.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import random
import re
import time
from dataclasses import dataclass
from pathlib import Path

from .config import Settings, settings as default_settings


# --- model identifiers --------------------------------------------------------

SONNET_MODEL = "claude-sonnet-4-5"
HAIKU_MODEL = "claude-haiku-4-5"

# Approximate USD-per-million-tokens prices for cost estimation. Replace with
# live prices if/when Anthropic publishes a different schedule. Used only for
# logging/budget estimation, not for billing.
PRICE_USD_PER_MTOK = {
    SONNET_MODEL: {"input": 3.0, "output": 15.0},
    HAIKU_MODEL: {"input": 1.0, "output": 5.0},
}


@dataclass
class LLMResponse:
    text: str
    input_tokens: int
    output_tokens: int
    model: str
    duration_s: float
    cost_usd: float
    mock: bool


# --- logging setup ------------------------------------------------------------

_logger: logging.Logger | None = None


def _get_logger(log_path: Path) -> logging.Logger:
    global _logger
    if _logger is not None:
        return _logger
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("uae_sim.llm")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.FileHandler(log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        logger.addHandler(handler)
    _logger = logger
    return logger


# --- mock LLM -----------------------------------------------------------------


class _MockLLM:
    """Deterministic-but-varied responses keyed off prompt content.

    Persona-style prompts return a short first-person blurb seeded by hashing
    the agent's structured fields out of the user message. Generic prompts
    return a structured stub. The point is to keep downstream code paths
    exercising real shapes without burning API credit.
    """

    def respond(self, system: str | None, messages: list[dict], max_tokens: int) -> str:
        joined = json.dumps(messages, sort_keys=True, ensure_ascii=False)
        seed_int = int(hashlib.sha256(joined.encode("utf-8")).hexdigest(), 16) % (2**32)
        rng = random.Random(seed_int)

        user_text = ""
        for m in messages:
            if m.get("role") == "user":
                content = m.get("content", "")
                user_text = content if isinstance(content, str) else str(content)
                break

        if "STRUCTURED PROFILE" in user_text and "first-person persona" in user_text:
            return self._persona(user_text, rng)
        if "REACTION TASK" in user_text:
            return self._reaction(user_text, rng)
        if "CRITIC TASK" in user_text:
            return self._critic(user_text, rng)
        if "STAKES TASK" in user_text:
            return self._stakes(user_text, rng)
        if "EQUILIBRIUM TASK" in user_text:
            return self._equilibrium(user_text, rng)
        if "SYNTHESIS TASK" in user_text:
            return self._synthesis(user_text, rng)
        if "GENERATOR TASK" in user_text:
            return self._generator(user_text, rng)
        return self._generic(user_text, rng)

    @staticmethod
    def _extract(label: str, blob: str) -> str:
        for line in blob.splitlines():
            stripped = line.strip()
            if stripped.startswith(f"- {label}"):
                _, _, value = stripped.partition(":")
                value = value.strip()
                # Drop any "(human-friendly name)" suffix so the bare token
                # matches the enum-style keys used in the bias dictionaries.
                if "(" in value:
                    value = value.split("(", 1)[0].strip()
                return value
        return ""

    def _persona(self, user_text: str, rng: random.Random) -> str:
        nationality = self._extract("nationality cluster", user_text) or "expat"
        emirate = self._extract("emirate", user_text) or "dubai"
        income = self._extract("income tier", user_text) or "aed_5_15k"
        archetype = self._extract("insurance archetype", user_text) or "mandatory_motor"
        primary = self._extract("primary language", user_text) or "english"

        names = {
            "emirati": ["Ahmed", "Mariam", "Khalid", "Shamma", "Rashid", "Hessa"],
            "western_expat": ["Tom", "Sarah", "James", "Emma", "Chris", "Olivia"],
            "arab_expat": ["Omar", "Layla", "Hassan", "Nour", "Karim", "Rana"],
            "south_asian_professional": ["Rahul", "Priya", "Aamir", "Sneha", "Vikram", "Ayesha"],
            "south_asian_working_class": ["Imran", "Suresh", "Ravi", "Asha", "Bilal", "Mohammed"],
            "filipino_se_asian": ["Maria", "John Paul", "Joy", "Mark", "Grace", "Rico"],
            "other": ["Alex", "Anna", "Sami", "Lina", "Yusuf", "Zara"],
        }
        opener_details = {
            "dubai": "the Metro hum on the way to work",
            "abu_dhabi": "the Corniche walk before the heat builds",
            "sharjah": "crossing the bridge into Dubai before the morning jam",
            "northern_emirates": "the quiet drive down E11 from RAK",
        }
        income_pinch = {
            "under_5k": "every dirham is counted before remittance day",
            "aed_5_15k": "the rent renewal letter sits unopened on the counter",
            "aed_15_40k": "the school fees invoice came in heavier than last year",
            "aed_40_80k": "the savings plan contributions are on autopilot but feel slow",
            "aed_80k_plus": "the question now is which assets to actually leave behind",
        }
        archetype_thread = {
            "mandatory_motor": "I just got the renewal SMS and I haven't decided whether to switch.",
            "mandatory_health": "The new clinic near home isn't on my company's network and I'm annoyed.",
            "self_paid_health": "My broker keeps asking about maternity cover; I keep dodging the call.",
            "life_savings": "Someone at work mentioned an education plan and I can't tell if it's a real product or a sales pitch.",
            "home_contents": "After the storm last month I started looking at contents cover for the first time.",
            "specialty": "The valuation on the watch came back higher than the schedule on my policy.",
        }

        name_pool = names.get(nationality, names["other"])
        name = rng.choice(name_pool)
        opener = opener_details.get(emirate, "the morning commute")
        money = income_pinch.get(income, "the budget never quite balances")
        thread = archetype_thread.get(archetype, "")

        body = (
            f"My name is {name}. {opener.capitalize()} is the part of the day that is mine alone. "
            "After that, the day belongs to whoever is messaging the loudest — work, family, the building "
            "watchman, the school WhatsApp group. "
            f"I think in {primary.replace('_', ' ')} when I'm tired and in English when I'm trying to sound "
            "competent, which is most of the time. "
            f"This month, {money}. "
            f"{thread} "
            "Insurance is one of those things I only think about when something forces me to — a renewal, a "
            "neighbour who claimed, a forwarded message from a cousin. "
            "I don't trust glossy brochures. I trust the friend who actually had to make a claim and tell me "
            "honestly whether the company picked up the phone. "
            "Tonight I'll cook, scroll a little, and put off the renewal one more day. "
            f"[mock-persona seed={hashlib.md5(user_text.encode()).hexdigest()[:8]}]"
        )
        return body

    def _reaction(self, user_text: str, rng: random.Random) -> str:
        nationality = self._extract("nationality cluster", user_text) or "other"
        emirate = self._extract("emirate", user_text) or "dubai"
        income = self._extract("income tier", user_text) or "aed_5_15k"
        archetype = self._extract("insurance archetype", user_text) or "mandatory_motor"

        # Pull stimulus block out
        stim = ""
        if "STIMULUS" in user_text:
            after = user_text.split("STIMULUS", 1)[1]
            stim = after.split("REACTION TASK", 1)[0].strip()
        stim_l = stim.lower()

        # Heuristic cues in the stimulus
        public_share = any(k in stim_l for k in ["instagram", "tiktok", "post", "share a photo", "video review", "hashtag", "#"])
        prize = any(k in stim_l for k in ["win", "prize", "mercedes", "iphone", "giveaway"])
        price_cut = any(k in stim_l for k in ["reduced", "discount", "cheaper", "% off", "lower price", "5%"])
        cash_offer = any(k in stim_l for k in ["aed credit", "cashback", "credit for", "100 aed", "200 aed"])

        # Base sentiment by archetype temperament
        base = {
            "mandatory_motor": 0.05,
            "mandatory_health": 0.0,
            "self_paid_health": 0.1,
            "life_savings": -0.05,
            "home_contents": 0.0,
            "specialty": 0.1,
        }.get(archetype, 0.0)

        sentiment = base
        action = 0.15

        # Public-sharing comfort by nationality
        share_comfort = {
            "emirati": -0.45,
            "arab_expat": -0.15,
            "south_asian_professional": 0.05,
            "south_asian_working_class": -0.1,
            "filipino_se_asian": 0.35,
            "western_expat": -0.05,
            "other": 0.0,
        }.get(nationality, 0.0)

        if public_share:
            sentiment += share_comfort
            action += max(0.0, share_comfort) * 0.6
        if prize:
            # Mercedes is a yawn for high-income, real for low-income
            if income in ("under_5k", "aed_5_15k"):
                sentiment += 0.2
                action += 0.2
            elif income in ("aed_40_80k", "aed_80k_plus"):
                sentiment -= 0.15
                action -= 0.05
        if cash_offer:
            if income in ("under_5k", "aed_5_15k"):
                sentiment += 0.3
                action += 0.35
            else:
                sentiment += 0.05
                action += 0.05
        if price_cut:
            sentiment += 0.15
            action += 0.1 if archetype in ("mandatory_motor", "mandatory_health") else 0.03

        # Add jitter so two similar agents are not identical
        sentiment += rng.uniform(-0.25, 0.25)
        action += rng.uniform(-0.1, 0.15)

        sentiment = max(-1.0, min(1.0, round(sentiment, 2)))
        action = max(0.0, min(1.0, round(action, 2)))

        # Tags
        tags: list[str] = []
        if public_share and share_comfort < -0.1:
            tags.append("public-sharing-uncomfortable")
        if public_share and share_comfort > 0.2:
            tags.append("social-engaged")
        if prize and income in ("under_5k", "aed_5_15k"):
            tags.append("aspirational-prize-pull")
        if prize and income in ("aed_40_80k", "aed_80k_plus"):
            tags.append("luxury-prize-indifferent")
        if cash_offer and income in ("under_5k", "aed_5_15k"):
            tags.append("cash-incentive-strong")
        if price_cut:
            tags.append("price-sensitive")
        if archetype == "specialty":
            tags.append("niche-cover-mindset")
        if archetype == "life_savings":
            tags.append("long-horizon-skeptic")
        if not tags:
            tags = ["neutral-passerby", "renewal-cycle-only"]
        tags = tags[:3]

        # Reaction text fragments
        nat_voice = {
            "emirati": "Honestly, I don't post about my private life like that.",
            "arab_expat": "I'd talk to family before doing anything public.",
            "south_asian_professional": "I'd weigh it against the renewal I already have.",
            "south_asian_working_class": "Every dirham counts; I'd ask my friends in the labour camp first.",
            "filipino_se_asian": "I share with my friends online a lot, so this is my kind of thing.",
            "western_expat": "I'd Google the company before I clicked anything.",
            "other": "I'd probably scroll past the first time and only look if a friend mentioned it.",
        }.get(nationality, "")

        emirate_grain = {
            "dubai": "On the way home from work I see ten of these ads a week.",
            "abu_dhabi": "Most of my decisions get made over coffee with family, not on social media.",
            "sharjah": "By the time I get home from the bridge traffic, the last thing I want is another offer.",
            "northern_emirates": "Out here we don't see this kind of campaign as often, so it stands out.",
        }.get(emirate, "")

        if sentiment > 0.3:
            stance = "I'd actually consider this — it lands for me."
        elif sentiment < -0.3:
            stance = "Not for me. It feels off given how I think about money and privacy."
        else:
            stance = "I'm somewhere in the middle. It's not bad, it's not for me either."

        reaction_text = " ".join([nat_voice, emirate_grain, stance]).strip()
        if not reaction_text:
            reaction_text = stance

        payload = {
            "reaction_text": reaction_text,
            "sentiment_score": sentiment,
            "action_likelihood": action,
            "segment_tags": tags,
        }
        return json.dumps(payload, ensure_ascii=False)

    def _critic(self, user_text: str, rng: random.Random) -> str:
        nationality = self._extract("nationality cluster", user_text) or "other"
        emirate = self._extract("emirate", user_text) or "dubai"
        income = self._extract("income tier", user_text) or "aed_5_15k"
        archetype = self._extract("insurance archetype", user_text) or "mandatory_motor"
        primary = self._extract("primary language", user_text) or "english"

        idea = ""
        if "CAMPAIGN IDEA" in user_text:
            after = user_text.split("CAMPAIGN IDEA", 1)[1]
            idea = after.split("CRITIC TASK", 1)[0].strip()
        idea_l = idea.lower()

        public_share = any(k in idea_l for k in ["instagram", "tiktok", "post", "share a photo", "video review", "hashtag", "#"])
        prize = any(k in idea_l for k in ["win", "prize", "mercedes", "iphone", "giveaway"])
        price_cut = any(k in idea_l for k in ["reduced", "discount", "cheaper", "% off", "lower price", "5%"])
        cash_offer = any(k in idea_l for k in ["aed credit", "cashback", "credit for", "100 aed", "200 aed"])

        objections: list[str] = []
        flags: list[str] = []
        breaks = 0  # how many "hard" objections fire — drives would_survive

        # Public-sharing tension
        if public_share and nationality in ("emirati", "arab_expat"):
            objections.append(
                "Asking people like me to post family or pet photos publicly to win something feels off — this is private territory."
            )
            flags.append("public-imagery-sensitive")
            breaks += 1
        if public_share and nationality == "south_asian_working_class":
            objections.append(
                "Most of my friends don't post on Instagram for prizes; we share on WhatsApp groups. The channel is wrong for us."
            )
            flags.append("channel-mismatch-working-class")
            breaks += 1
        if public_share and primary in ("malayalam", "hindi_urdu", "tagalog") and "english" not in idea_l:
            flags.append("language-register-english-only")

        # Luxury prize misalignment
        if prize and "mercedes" in idea_l and income in ("aed_40_80k", "aed_80k_plus"):
            objections.append(
                "A Mercedes giveaway from an insurance brand reads as gimmicky — not the trust signal I look for."
            )
            flags.append("luxury-prize-misalignment")
            breaks += 1
        if prize and "mercedes" in idea_l and income in ("under_5k", "aed_5_15k"):
            objections.append(
                "The prize is great in theory, but odds are a million to one and meanwhile my real renewal is still expensive."
            )
            flags.append("aspirational-prize-cynicism")
        if prize and not cash_offer and income == "under_5k":
            objections.append(
                "I'd rather they cut my premium by 50 dirhams than dangle a prize I'll never win."
            )
            breaks += 1

        # Cash-offer angle
        if cash_offer and income in ("aed_40_80k", "aed_80k_plus"):
            objections.append(
                "100 AED is not enough to make me publicly endorse an insurance brand on TikTok — the social cost is higher."
            )
            flags.append("incentive-too-low-for-segment")
            breaks += 1
        if cash_offer and archetype == "specialty":
            objections.append(
                "I deal with my insurer through a broker for high-value items; cash-for-content offers feel mass-market and unserious."
            )

        # Price-cut angle
        if price_cut and archetype in ("mandatory_motor", "mandatory_health"):
            objections.append(
                "5% off is not a story — every competitor advertises that during renewal season; what is actually different here?"
            )
            flags.append("undifferentiated-price-message")
        if price_cut and nationality == "south_asian_working_class":
            objections.append(
                "5% off a 1,200 dirham policy is 60 dirhams. Tell me what I actually save in real money."
            )

        # Archetype-specific concerns
        if archetype == "life_savings":
            objections.append(
                "I make these decisions on a 10-year horizon. Stunts and prize draws don't move me; show me underwriting credibility."
            )
            flags.append("long-horizon-skeptic")
        if archetype == "mandatory_health" and public_share:
            objections.append(
                "Health is private. Tying it to public social posting is a category mismatch."
            )
            flags.append("health-privacy-mismatch")
            breaks += 1

        # Always-on generic critic to ensure 2+ objections
        if len(objections) < 2:
            objections.append(
                f"From an {emirate} {archetype.replace('_', ' ')} angle, the idea does not address the actual reason I'd switch insurer — claims experience and price."
            )
        if len(objections) < 2:
            objections.append(
                "There's no proof point. Insurance trust is built by stories of paid claims, not by promotions."
            )

        # Cap to 3
        objections = objections[:3]
        flags = list(dict.fromkeys(flags))[:3]

        would_survive = breaks < 2 and rng.random() > 0.15
        # Add a touch of seeded variability so two near-identical critics don't agree 100%.
        if breaks == 1 and rng.random() < 0.3:
            would_survive = False

        payload = {
            "objections": objections,
            "would_survive": bool(would_survive),
            "cultural_flags": flags,
        }
        return json.dumps(payload, ensure_ascii=False)

    def _stakes(self, user_text: str, rng: random.Random) -> str:
        nationality = self._extract("nationality cluster", user_text) or "other"
        income = self._extract("income tier", user_text) or "aed_5_15k"
        archetype = self._extract("insurance archetype", user_text) or "mandatory_motor"

        # Pull idea list (lines starting with "- idea_..." in the IDEAS block).
        ideas: list[tuple[str, str]] = []
        if "IDEAS" in user_text:
            block = user_text.split("IDEAS", 1)[1].split("STAKES TASK", 1)[0]
            for line in block.splitlines():
                m = re.match(r"\s*-\s*(idea_\S+)\s*::\s*(.+)", line)
                if m:
                    ideas.append((m.group(1), m.group(2).strip()))
        if not ideas:
            return json.dumps(
                {"attention_pick": None, "money_pick": None, "social_picks": [], "action_pick": None}
            )

        def cues(text: str) -> dict:
            t = text.lower()
            return {
                "public_share": any(k in t for k in ["instagram", "tiktok", "post", "share", "hashtag", "#"]),
                "video": "video" in t or "tiktok" in t,
                "prize": any(k in t for k in ["win", "prize", "mercedes", "iphone", "giveaway"]),
                "luxury_prize": "mercedes" in t or "iphone 15 pro" in t,
                "cash": any(k in t for k in ["aed credit", "cashback", "credit ", " aed when", "dirham", "100 aed", "200 aed", "50 aed"]),
                "discount": any(k in t for k in ["%", "discount", "reduced", "cheaper", "lower price"]),
                "free_value": any(k in t for k in ["free", "complimentary", "no charge"]),
                "claim_story": any(k in t for k in ["claim", "paid out", "real customer", "story"]),
                "broker": "broker" in t or "advisor" in t,
                "language_arabic": "arabic" in t,
                "english_only": "english" in t and "arabic" not in t,
            }

        def score_for(stake: str, idea_text: str) -> float:
            c = cues(idea_text)
            s = rng.uniform(0.0, 0.25)  # baseline jitter so ties are rare

            if stake == "attention":
                if c["luxury_prize"]:
                    s += 1.0
                if c["public_share"]:
                    s += 0.6
                if c["video"]:
                    s += 0.3
                if c["free_value"]:
                    s += 0.4
                if c["prize"]:
                    s += 0.5
                # Emiratis less attracted to public-sharing hooks for attention
                if c["public_share"] and nationality == "emirati":
                    s -= 0.5
                if c["public_share"] and nationality == "arab_expat":
                    s -= 0.3
                if c["public_share"] and nationality == "filipino_se_asian":
                    s += 0.4
                # Working-class Arabic-language affinity
                if c["language_arabic"] and nationality in ("emirati", "arab_expat", "south_asian_working_class"):
                    s += 0.3

            elif stake == "money":
                # money = "would I pay 50 AED of attention to engage"
                if c["cash"] and income in ("under_5k", "aed_5_15k"):
                    s += 1.0
                elif c["cash"]:
                    s += 0.3
                if c["discount"] and archetype in ("mandatory_motor", "mandatory_health"):
                    s += 0.7
                if c["free_value"]:
                    s += 0.6
                if c["claim_story"] and archetype in ("life_savings", "specialty"):
                    s += 0.6
                if c["broker"] and archetype == "specialty":
                    s += 0.5
                if c["luxury_prize"] and income in ("aed_40_80k", "aed_80k_plus"):
                    s -= 0.4
                if c["public_share"] and nationality == "emirati":
                    s -= 0.5

            elif stake == "social":
                if c["luxury_prize"]:
                    s += 0.8
                if c["public_share"] and nationality == "filipino_se_asian":
                    s += 0.7
                if c["public_share"] and nationality in ("emirati", "arab_expat"):
                    s -= 0.6
                if c["cash"] and income in ("under_5k", "aed_5_15k"):
                    s += 0.6
                if c["free_value"]:
                    s += 0.5
                if c["claim_story"]:
                    s += 0.4

            elif stake == "action":
                if c["cash"] and income in ("under_5k", "aed_5_15k"):
                    s += 1.0
                if c["discount"] and archetype in ("mandatory_motor", "mandatory_health"):
                    s += 0.9
                if c["free_value"]:
                    s += 0.7
                if c["claim_story"] and archetype in ("life_savings", "specialty"):
                    s += 0.6
                if c["broker"] and archetype == "specialty":
                    s += 0.5
                if c["public_share"] and nationality == "emirati":
                    s -= 0.4
                if c["luxury_prize"] and income in ("aed_40_80k", "aed_80k_plus"):
                    s -= 0.3

            return s

        # Compute per-stake winners.
        ids_only = [i[0] for i in ideas]

        def best(stake: str) -> str:
            scored = [(score_for(stake, text), idea_id) for idea_id, text in ideas]
            scored.sort(reverse=True)
            return scored[0][1]

        attention = best("attention")
        action = best("action")

        # Money: allow None if all scores below 0.6 (i.e. nothing crosses paying threshold)
        money_scored = [(score_for("money", text), idea_id) for idea_id, text in ideas]
        money_scored.sort(reverse=True)
        money_pick: str | None = money_scored[0][1] if money_scored[0][0] >= 0.6 else None
        # Random subset of agents will say "no" to money entirely (15%) to avoid 100% participation
        if rng.random() < 0.15:
            money_pick = None

        # Social: top 2 distinct
        social_scored = [(score_for("social", text), idea_id) for idea_id, text in ideas]
        social_scored.sort(reverse=True)
        social_picks: list[str] = []
        for _, sid in social_scored:
            if sid not in social_picks:
                social_picks.append(sid)
            if len(social_picks) == 2:
                break
        if len(social_picks) < 2 and len(ids_only) >= 2:
            for sid in ids_only:
                if sid not in social_picks:
                    social_picks.append(sid)
                if len(social_picks) == 2:
                    break

        return json.dumps(
            {
                "attention_pick": attention,
                "money_pick": money_pick,
                "social_picks": social_picks,
                "action_pick": action,
            }
        )

    def _equilibrium(self, user_text: str, rng: random.Random) -> str:
        nationality = self._extract("nationality cluster", user_text) or "other"
        income = self._extract("income tier", user_text) or "aed_5_15k"
        archetype = self._extract("insurance archetype", user_text) or "mandatory_motor"

        # Extract idea text
        idea = ""
        if "IDEA\n" in user_text:
            after = user_text.split("IDEA\n", 1)[1]
            idea = after.split("\n\n", 1)[0].strip()
        idea_l = idea.lower()
        cues = {
            "public_share": any(k in idea_l for k in ["instagram", "tiktok", "post", "share", "hashtag", "#"]),
            "luxury_prize": "mercedes" in idea_l or "iphone" in idea_l,
            "cash": any(k in idea_l for k in ["aed credit", "cashback", "credit ", " aed when", "100 aed", "200 aed", "free", "supermarket credit"]),
            "discount": any(k in idea_l for k in ["%", "discount", "reduced", "cheaper"]),
            "claim_story": any(k in idea_l for k in ["claim", "story", "real customer"]),
            "broker": "broker" in idea_l or "advisor" in idea_l,
            "language_arabic": "arabic" in idea_l,
            "bland": any(k in idea_l for k in ["new logo", "updated website", "rebrand"]),
        }

        # Round 1 base sentiment from agent × cue
        base = 0.0
        if cues["luxury_prize"]:
            base += 0.4 if income in ("under_5k", "aed_5_15k") else -0.1
        if cues["public_share"]:
            base += {
                "emirati": -0.5,
                "arab_expat": -0.2,
                "south_asian_working_class": -0.1,
                "filipino_se_asian": 0.4,
                "south_asian_professional": 0.1,
                "western_expat": -0.05,
            }.get(nationality, 0.0)
        if cues["cash"] and income in ("under_5k", "aed_5_15k"):
            base += 0.45
        if cues["cash"] and income in ("aed_40_80k", "aed_80k_plus"):
            base += 0.05
        if cues["discount"] and archetype in ("mandatory_motor", "mandatory_health"):
            base += 0.3
        if cues["claim_story"]:
            base += 0.25 if archetype in ("life_savings", "specialty") else 0.05
        if cues["broker"] and archetype == "specialty":
            base += 0.45
        if cues["language_arabic"] and nationality in ("emirati", "arab_expat"):
            base += 0.15
        if cues["bland"]:
            base -= 0.15

        # Pull previous self if present
        prev_self = None
        m = re.search(
            r"YOUR PREVIOUS POSITION\s*\n(.+?)\n\n",
            user_text,
            re.DOTALL,
        )
        if m:
            block = m.group(1)
            sm = re.search(r"sentiment_score=([-+]?[0-9.]+)", block)
            am = re.search(r"action_likelihood=([0-9.]+)", block)
            if sm and am:
                prev_self = {
                    "sentiment_score": float(sm.group(1)),
                    "action_likelihood": float(am.group(1)),
                }

        # Pull neighbours (from list lines beginning with "- ")
        nb_sentiments: list[float] = []
        if "WHAT YOUR NEIGHBOURS SAID LAST ROUND" in user_text:
            after = user_text.split("WHAT YOUR NEIGHBOURS SAID LAST ROUND", 1)[1]
            block = after.split("EQUILIBRIUM TASK", 1)[0]
            for line in block.splitlines():
                m2 = re.search(r"sentiment=([-+]?[0-9.]+)", line)
                if m2:
                    nb_sentiments.append(float(m2.group(1)))

        # Round 1 (no prev_self): start at base + jitter
        if prev_self is None:
            sentiment = base + rng.uniform(-0.2, 0.2)
        else:
            sentiment = prev_self["sentiment_score"]
            if nb_sentiments:
                avg_n = sum(nb_sentiments) / len(nb_sentiments)
                # Conformity strength varies by nationality / archetype
                conformity = {
                    "emirati": 0.18,
                    "arab_expat": 0.22,
                    "south_asian_working_class": 0.32,
                    "filipino_se_asian": 0.30,
                    "south_asian_professional": 0.22,
                    "western_expat": 0.15,
                }.get(nationality, 0.22)
                # Specialty archetype is stubborn (long-considered domain)
                if archetype == "specialty":
                    conformity *= 0.5
                if archetype == "life_savings":
                    conformity *= 0.7
                # Polarisation: if neighbour avg is far from current self AND
                # the agent comes from a high-pride cluster, push slightly
                # AWAY from neighbours.
                gap = avg_n - sentiment
                if abs(gap) > 0.6 and nationality in ("emirati", "western_expat"):
                    sentiment -= 0.08 * (1 if gap > 0 else -1)
                else:
                    sentiment += conformity * gap
            # mild decay toward 0 if no movement (boredom)
            sentiment *= 0.97
            sentiment += rng.uniform(-0.06, 0.06)

        sentiment = max(-1.0, min(1.0, round(sentiment, 3)))
        # Action likelihood = function of sentiment + cue × demographic
        base_action = 0.5 + 0.4 * sentiment
        if cues["cash"] and income in ("under_5k", "aed_5_15k"):
            base_action += 0.15
        if cues["broker"] and archetype == "specialty":
            base_action += 0.1
        action = max(0.0, min(1.0, round(base_action + rng.uniform(-0.06, 0.06), 3)))

        # Reasoning text — short, one sentence, references neighbours if any
        if not nb_sentiments:
            reasons = {
                True: "First impression — this lands or doesn't given who I am.",
                False: "First impression — feels off for someone in my situation.",
            }
            reasoning = reasons[sentiment > 0]
        else:
            avg_n = sum(nb_sentiments) / len(nb_sentiments)
            if avg_n > sentiment + 0.2:
                reasoning = "Hearing my circle warm up to it nudged me a bit closer."
            elif avg_n < sentiment - 0.2:
                reasoning = "Watching my circle dismiss it makes me question my own take."
            else:
                reasoning = "My neighbours and I are mostly on the same page; I'm holding firm."

        payload = {
            "sentiment_score": sentiment,
            "action_likelihood": action,
            "reasoning": reasoning,
        }
        return json.dumps(payload, ensure_ascii=False)

    def _synthesis(self, user_text: str, rng: random.Random) -> str:
        # ----- Extract structured data back out of the prompt -----
        ideas: list[tuple[str, str]] = []
        if "IDEAS UNDER REVIEW" in user_text:
            block = user_text.split("IDEAS UNDER REVIEW", 1)[1].split("STAGE 2", 1)[0]
            for line in block.splitlines():
                m = re.match(r"\s*-\s*(idea_\S+)\s*::\s*(.+)", line)
                if m:
                    ideas.append((m.group(1), m.group(2).strip()))

        # Stage 2 per-idea survival
        s2: dict[str, dict] = {}
        if "STAGE 2" in user_text:
            block = user_text.split("STAGE 2", 1)[1].split("STAGE 3", 1)[0]
            current = None
            for line in block.splitlines():
                m = re.match(r"\s*-\s*(idea_\S+):\s*survival\s+(\d+)/(\d+)", line)
                if m:
                    current = m.group(1)
                    s2[current] = {
                        "survival": int(m.group(2)),
                        "total": int(m.group(3)),
                        "objections": [],
                        "flags": {},
                    }
                    continue
                if current and "obj:" in line:
                    s2[current]["objections"].append(line.split("obj:", 1)[1].strip())
                elif current and "flags:" in line:
                    flags_str = line.split("flags:", 1)[1].strip()
                    for chunk in flags_str.split(","):
                        chunk = chunk.strip()
                        m2 = re.match(r"(.+?)×(\d+)", chunk)
                        if m2:
                            s2[current]["flags"][m2.group(1).strip()] = int(m2.group(2))

        # Stage 3 overall rankings + per-nationality top action picks
        s3_rank: dict[str, dict[str, float]] = {}
        if "STAGE 3" in user_text:
            block = user_text.split("STAGE 3", 1)[1].split("STAGE 4", 1)[0]
            in_table = False
            for line in block.splitlines():
                if "attention" in line and "money" in line and "social" in line:
                    in_table = True
                    continue
                if in_table:
                    m = re.match(
                        r"\s*(idea_\S+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", line
                    )
                    if m:
                        s3_rank[m.group(1)] = {
                            "attention": float(m.group(2)),
                            "money": float(m.group(3)),
                            "social": float(m.group(4)),
                            "action": float(m.group(5)),
                        }
                    elif line.strip() == "":
                        in_table = False

        s3_action_by_nat: dict[str, tuple[str, float]] = {}
        if "Action share by nationality" in user_text:
            block = user_text.split("Action share by nationality", 1)[1].split("STAGE 4", 1)[0]
            for line in block.splitlines():
                m = re.match(r"\s*(\S+)\s*->\s*(idea_\S+)\s*\(([\d.]+)\)", line)
                if m:
                    s3_action_by_nat[m.group(1)] = (m.group(2), float(m.group(3)))

        # Stage 4 per-idea verdict + sentiment drift + nationality range
        s4: dict[str, dict] = {}
        if "STAGE 4" in user_text:
            block = user_text.split("STAGE 4", 1)[1].split("SYNTHESIS TASK", 1)[0]
            current = None
            for line in block.splitlines():
                m = re.match(
                    r"\s*-\s*(idea_\S+):\s*r1 mean=([-+]?[\d.]+) std=([\d.]+)\s+->\s+r\d+ mean=([-+]?[\d.]+) std=([\d.]+)",
                    line,
                )
                if m:
                    current = m.group(1)
                    s4[current] = {
                        "r1_mean": float(m.group(2)),
                        "r1_std": float(m.group(3)),
                        "rN_mean": float(m.group(4)),
                        "rN_std": float(m.group(5)),
                        "verdict": "",
                        "amp_kill": "",
                        "nat_range": "",
                    }
                    continue
                if current and "verdict:" in line:
                    s4[current]["verdict"] = line.split("verdict:", 1)[1].strip()
                elif current and "amplifiers/killers" in line:
                    s4[current]["amp_kill"] = line.split(":", 1)[1].strip()
                elif current and "nationality delta range" in line:
                    s4[current]["nat_range"] = line.split(":", 1)[1].strip()

        # ----- Composite scoring -----
        def composite(idea_id: str) -> float:
            r3 = s3_rank.get(idea_id, {})
            r4 = s4.get(idea_id, {})
            r2 = s2.get(idea_id, {})
            survival_rate = (
                r2["survival"] / max(r2["total"], 1) if r2 else 0.5
            )
            score = (
                0.20 * survival_rate
                + 0.15 * r3.get("attention", 0)
                + 0.10 * r3.get("social", 0)
                + 0.15 * r3.get("money", 0)
                + 0.30 * r3.get("action", 0)
                + 0.15 * (0.5 + r4.get("rN_mean", 0) * 0.5)  # map [-1..1] to [0..1]
                - 0.10 * r4.get("rN_std", 0)
            )
            return max(0.0, min(1.0, round(score, 3)))

        scored = [(composite(i[0]), i[0], i[1]) for i in ideas]
        scored.sort(reverse=True)

        # ----- Ranked-ideas payload -----
        ranked: list[dict] = []
        for rank, (score, idea_id, text) in enumerate(scored, start=1):
            r2 = s2.get(idea_id, {})
            r3 = s3_rank.get(idea_id, {})
            r4 = s4.get(idea_id, {})

            strengths: list[str] = []
            risks: list[str] = []

            if r3.get("action", 0) >= 0.4:
                strengths.append(
                    f"strong action share ({r3['action']:.2f}) — agents would actually click, not just notice"
                )
            if r3.get("attention", 0) >= 0.5:
                strengths.append(
                    f"high attention pull ({r3['attention']:.2f}) — wins the scroll"
                )
            if r3.get("money", 0) >= 0.4:
                strengths.append(
                    f"willingness-to-pay ({r3['money']:.2f}) holds up — value reads as concrete"
                )
            if r2 and r2["survival"] / max(r2["total"], 1) >= 0.7:
                strengths.append(
                    f"survives the critic gauntlet ({r2['survival']}/{r2['total']})"
                )
            if r4 and "stable" in r4.get("verdict", "").lower():
                strengths.append("stable acceptance through Stage 4 rounds")

            if r4 and "polaris" in r4.get("verdict", "").lower():
                risks.append(
                    f"Stage 4 verdict: {r4['verdict']}; nationality drift: {r4.get('nat_range', '')}"
                )
            if r4 and "fades" in r4.get("verdict", "").lower():
                risks.append("decays through social rounds — first impression overstates appeal")
            if r4 and "flat" in r4.get("verdict", "").lower():
                risks.append("flat trajectory — may not generate organic word of mouth")
            if r2 and r2["survival"] / max(r2["total"], 1) <= 0.4:
                risks.append(
                    f"only {r2['survival']}/{r2['total']} critics let it through — major objections live underneath"
                )
            if r2 and r2.get("flags"):
                top_flag = next(iter(r2["flags"].items()), None)
                if top_flag:
                    risks.append(f"cultural flag dominates: {top_flag[0]} (×{top_flag[1]})")
            if not strengths:
                strengths.append("no obvious strength — review whether to keep in consideration")
            if not risks:
                risks.append("no major flags raised across stages")

            # Headline string
            verdict = (r4.get("verdict") if r4 else "") or ""
            v = verdict.lower()
            action_share = r3.get("action", 0)
            if "polaris" in v:
                headline = "Wins on first contact, splits the audience under social pressure."
            elif "stable" in v or "acceptance" in v:
                headline = "Lands well and holds — high-confidence pick."
            elif "fades" in v:
                headline = "Strong opening, weak follow-through — would underperform in the wild."
            elif "flat" in v:
                headline = "Doesn't move the needle — neither loved nor hated."
            elif "broadly positive" in v:
                headline = "Solid overall, a few segments will push back."
            elif "drift toward consensus" in v and r4.get("rN_mean", 0) > 0.1:
                headline = "Quietly converges to a positive read — safe but unspectacular."
            elif "drift toward consensus" in v:
                headline = "Drifts to neutral consensus — neither hero nor zero."
            elif action_share >= 0.4:
                headline = "Pulls real action — the kind of idea that converts."
            elif action_share <= 0.05:
                headline = "Almost nobody would actually act on this."
            else:
                headline = "Mid-table performer — strengths exist but so do gaps."

            ranked.append(
                {
                    "idea_id": idea_id,
                    "rank": rank,
                    "score": score,
                    "headline": headline,
                    "text": text,
                    "strengths": strengths[:3],
                    "risks": risks[:3],
                }
            )

        # ----- Segment heatmap (use stage 3 by_nationality action share if present) -----
        seg_heatmap: dict = {"by_nationality_action": {}}
        for nat, (top_idea, share) in s3_action_by_nat.items():
            seg_heatmap["by_nationality_action"][nat] = {top_idea: round(share, 3)}

        # ----- Insights -----
        insights: list[str] = []
        # Insight 1: stage 2 vs stage 4 disagreement
        for idea_id, _, _ in scored[:3]:
            r2 = s2.get(idea_id, {})
            r4 = s4.get(idea_id, {})
            if r2 and r4:
                survives = r2["survival"] / max(r2["total"], 1)
                if survives >= 0.6 and "polaris" in r4.get("verdict", "").lower():
                    insights.append(
                        f"{idea_id} cleared the critic gauntlet ({r2['survival']}/{r2['total']}) "
                        "but polarises in Stage 4 — critics rationalised what their actual social "
                        "circle won't tolerate."
                    )
                    break
        # Insight 2: attention-vs-action gap
        for idea_id, _, _ in scored:
            r3 = s3_rank.get(idea_id, {})
            if r3 and r3.get("attention", 0) - r3.get("action", 0) >= 0.5:
                insights.append(
                    f"{idea_id} wins attention ({r3['attention']:.2f}) but loses action "
                    f"({r3['action']:.2f}) — eye-catching, not click-worthy. Treat as awareness, "
                    "not conversion."
                )
                break
        # Insight 3: nationality split
        for idea_id, _, _ in scored:
            r4 = s4.get(idea_id, {})
            if r4 and r4.get("nat_range"):
                insights.append(
                    f"{idea_id} sentiment drifts unevenly across nationalities ({r4['nat_range']}) — "
                    "segment-targeted creative will outperform a single national campaign."
                )
                break
        # Insight 4: top idea recommendation
        if scored:
            top = scored[0]
            insights.append(
                f"Top recommendation: {top[1]} (score {top[0]:.2f}). It scored highest on the "
                "weighted composite (action 30% / money 15% / survival 20% / attention 15% / "
                "Stage 4 stability 25%)."
            )
        # Insight 5: dead idea
        if scored:
            bottom = scored[-1]
            insights.append(
                f"Drop {bottom[1]} (score {bottom[0]:.2f}). It does not earn the slot in the mix."
            )
        insights = insights[:5]

        # ----- Confidence -----
        n_ideas = len(ideas)
        n_stages = sum(1 for x in (s2, s3_rank, s4) if x)
        if n_stages == 3 and n_ideas >= 3:
            confidence = "medium — three stages aligned; n=50 per Stage 4 idea limits power"
        elif n_stages == 3:
            confidence = "low-medium — three stages but few ideas to compare"
        elif n_stages == 2:
            confidence = "low — only two of three stages contributed"
        else:
            confidence = "low — most stages did not run"

        # ----- Watch-outs -----
        watch_outs: list[str] = []
        for idea_id, _, _ in scored[:3]:
            r4 = s4.get(idea_id, {})
            if r4 and "polaris" in r4.get("verdict", "").lower():
                watch_outs.append(
                    f"{idea_id} could win the war room and lose the launch — polarisation often "
                    "looks like virality on day one."
                )
        if not watch_outs:
            watch_outs.append(
                "Stage 4 networks were 50 agents per idea — small enough that a different sample "
                "could reorder the bottom of the table."
            )
        watch_outs.append(
            "Stake share-of-pick is forced choice — it tells you relative preference, not absolute "
            "demand. Recommend an in-market test before scaling spend."
        )
        if any("public-imagery-sensitive" in (s2.get(i, {}).get("flags", {}) or {}) for i in s2):
            watch_outs.append(
                "Public-imagery-sensitive flag fired — Emirati and Arab-expat creative reviews "
                "needed before media buy."
            )
        watch_outs = watch_outs[:4]

        # ----- Markdown report -----
        md_lines: list[str] = []
        if scored:
            top = scored[0]
            md_lines.append(f"# Synthesis report")
            md_lines.append("")
            md_lines.append(
                f"**Verdict: lead with `{top[1]}` (score {top[0]:.2f}).** "
                f"{ranked[0]['headline']}"
            )
            md_lines.append("")
        md_lines.append(f"_{confidence}_")
        md_lines.append("")
        md_lines.append("## Ranked ideas")
        md_lines.append("")
        md_lines.append("| Rank | Idea | Score | Headline |")
        md_lines.append("|---:|---|---:|---|")
        for r in ranked:
            md_lines.append(
                f"| {r['rank']} | `{r['idea_id']}` | {r['score']:.2f} | {r['headline']} |"
            )
        md_lines.append("")
        md_lines.append("## Key insights")
        md_lines.append("")
        for ins in insights:
            md_lines.append(f"- {ins}")
        md_lines.append("")
        md_lines.append("## Per-idea detail")
        md_lines.append("")
        for r in ranked:
            md_lines.append(f"### {r['rank']}. `{r['idea_id']}` — score {r['score']:.2f}")
            md_lines.append("")
            md_lines.append(f"> {r['text']}")
            md_lines.append("")
            md_lines.append("**Strengths**")
            for s in r["strengths"]:
                md_lines.append(f"- {s}")
            md_lines.append("")
            md_lines.append("**Risks**")
            for s in r["risks"]:
                md_lines.append(f"- {s}")
            md_lines.append("")
        md_lines.append("## What to keep an eye on")
        md_lines.append("")
        for w in watch_outs:
            md_lines.append(f"- {w}")
        md_lines.append("")
        md_lines.append("---")
        md_lines.append(
            "_Generated by the UAE Insurance Marketing Simulator (mock LLM mode — set "
            "`USE_REAL_LLM=true` for production-grade synthesis)._"
        )
        markdown_report = "\n".join(md_lines)

        payload = {
            "ranked_ideas": ranked,
            "segment_heatmap": seg_heatmap,
            "key_insights": insights,
            "confidence": confidence,
            "watch_outs": watch_outs,
            "markdown_report": markdown_report,
        }
        return json.dumps(payload, ensure_ascii=False)

    def _generator(self, user_text: str, rng: random.Random) -> str:
        # Pull goal, brand, target segments from the prompt.
        def _grab(label: str) -> str:
            m = re.search(rf"{label}:\s*(.+)", user_text)
            return m.group(1).strip() if m else ""

        goal = _grab("goal_text") or "grow new-customer acquisition in the UAE"
        brand = _grab("brand_context") or "UAE-based motor + home insurer"
        segs = _grab("target_segments") or ""
        seg_l = segs.lower()

        cultural = ""
        m = re.search(r"Cultural moment:\s*(.+)", user_text)
        if m:
            cultural = m.group(1).strip()

        # 20 angle-tagged idea templates. Each calls out specific UAE
        # texture (broker, Sharjah families, WhatsApp, supermarket credit)
        # so they don't read as generic insurance copy.
        templates = [
            ("cash_incentive", "Get 100 AED supermarket credit when you start or renew your motor policy this month — credited within 24 hours."),
            ("discount", "5% off your first year of home contents cover, with no premium hike at renewal if you don't claim."),
            ("free_trial", "First month of motor cover free when you switch — no auto-renewal, no card-on-file required to start."),
            ("public_social", "Post a 30-second TikTok review of your claim experience with #InsuredAndPaid and we'll add 50 AED to your wallet."),
            ("claim_story", "Read three real customer claim stories from Sharjah families on our site, then book a 10-minute WhatsApp call with a broker."),
            ("broker_advisor", "Free 20-minute call with a licensed UAE insurance advisor — Arabic, Hindi-Urdu, Tagalog, Malayalam, or English, your pick."),
            ("language_service", "All policy documents and renewal SMS available in Arabic, Hindi-Urdu, Malayalam, Tagalog and English — toggle in the app."),
            ("bundle", "Bundle motor + home contents and we'll cover one personal-belongings claim per year up to 2,000 AED with no excess."),
            ("loyalty_multi_year", "Lock in your premium for two years — no mid-term price increase, even if your no-claims streak breaks once."),
            ("referral", "Refer a family member or flatmate and you both get 75 AED off your next renewal — no cap, no expiry."),
            ("renewal_convenience", "Renewal SMS sent in your preferred language 30 days before expiry, with a one-tap WhatsApp link to compare quotes."),
            ("event_tied", "National Day promotion: motor policies bought between Dec 1-3 get free roadside assistance for 12 months."),
            ("mobile_first", "Buy a motor or home contents policy entirely from your phone in under 4 minutes — no signature, no scanner."),
            ("partnership", "Pay your premium with select Etisalat or du wallets and we'll waive the admin fee — small thing, but it's yours."),
            ("educational", "Free downloadable explainer in 5 languages: 'What your UAE health insurance actually covers (and what it doesn't)'."),
            ("whatsapp_concierge", "Add our WhatsApp concierge: claims, quotes, and policy questions in your preferred language — no IVR, no email loops."),
            ("specialty_hook", "Specialty cover for pet, jewellery, or laptop — schedule items individually, swap items mid-policy without paperwork."),
            ("customer_of_month", "Each month we feature one customer's claim story (with permission) and donate 500 AED to a UAE charity in their name."),
            ("sustainable", "Switch to paperless docs and we'll plant a ghaf tree in the UAE on your behalf for every renewal."),
            ("aspirational_prize", "Renew this quarter and enter a draw for a week's family staycation at a UAE resort — one winner per emirate."),
        ]

        # Light goal/brand-aware tweaks to the rationale string.
        target_hint = ""
        if "south_asian" in seg_l:
            target_hint = "Calibrated for South Asian segments where price clarity and language access drive trust."
        elif "filipino" in seg_l:
            target_hint = "Plays well with Filipino segments who share offers in WhatsApp and Facebook circles."
        elif "emirati" in seg_l:
            target_hint = "Stays away from public-imagery hooks; favours broker, language, and family channels."
        elif "western_expat" in seg_l:
            target_hint = "Leans on convenience, mobile-first, and credibility signals over price hooks."

        ideas: list[dict] = []
        for i, (angle, text) in enumerate(templates, start=1):
            rationale_bits = [f"angle: {angle}"]
            if target_hint:
                rationale_bits.append(target_hint)
            if cultural:
                rationale_bits.append(f"current moment: {cultural[:120]}")
            ideas.append(
                {
                    "id": f"idea_{i}",
                    "text": text,
                    "angle": angle,
                    "rationale": " · ".join(rationale_bits),
                }
            )

        # Add a tiny bit of variation so two consecutive runs aren't identical.
        rng.shuffle(ideas)
        # Re-id so they read 1..20 in shuffled order.
        for i, idea in enumerate(ideas, start=1):
            idea["id"] = f"idea_{i}"

        return json.dumps({"ideas": ideas}, ensure_ascii=False)

    def _generic(self, user_text: str, rng: random.Random) -> str:
        return json.dumps(
            {
                "mock": True,
                "note": "Set USE_REAL_LLM=true in .env to exercise the real model.",
                "echo_chars": len(user_text),
            }
        )


_mock = _MockLLM()


# --- real Anthropic client (lazily imported) ----------------------------------


_anthropic_client = None


def _get_anthropic_client(api_key: str):
    global _anthropic_client
    if _anthropic_client is None:
        from anthropic import AsyncAnthropic  # local import to avoid hard dep at stub time

        if not api_key:
            raise RuntimeError(
                "USE_REAL_LLM=true but ANTHROPIC_API_KEY is empty. Set it in .env."
            )
        _anthropic_client = AsyncAnthropic(api_key=api_key)
    return _anthropic_client


# --- the client ---------------------------------------------------------------


class LLMClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or default_settings
        self._sonnet_sem = asyncio.Semaphore(self.settings.max_concurrent_sonnet)
        self._haiku_sem = asyncio.Semaphore(self.settings.max_concurrent_haiku)

    async def call_sonnet(
        self,
        messages: list[dict],
        max_tokens: int = 2048,
        system: str | None = None,
    ) -> LLMResponse:
        async with self._sonnet_sem:
            return await self._call(SONNET_MODEL, messages, max_tokens, system)

    async def call_haiku(
        self,
        messages: list[dict],
        max_tokens: int = 1024,
        system: str | None = None,
    ) -> LLMResponse:
        async with self._haiku_sem:
            return await self._call(HAIKU_MODEL, messages, max_tokens, system)

    async def call_with_web_search(
        self,
        query: str,
        max_tokens: int = 2048,
    ) -> LLMResponse:
        """Sonnet + Anthropic ``web_search`` server tool.

        Gated on ``settings.use_real_llm`` exactly like the other call paths;
        when use_real_llm is False, returns a deterministic stub so callers
        can still run end-to-end at zero cost.
        """
        log_path = self.settings.data_dir / "llm.log"
        logger = _get_logger(log_path)

        if not self.settings.use_real_llm:
            t0 = time.perf_counter()
            await asyncio.sleep(0.01)
            stub = (
                "{\n"
                '  "current_news_summary": "[mock-web] UAE motor and health rates competitive; '
                'digital onboarding push by regulator continues.",\n'
                '  "cultural_moment": "[mock-web] Summer outbound travel season; school-year fees '
                'pressure on parents.",\n'
                '  "category_signals": ["aggregators dominate motor", "bancassurance dominates life"],\n'
                '  "recent_competitor_activity": ["price-led motor campaign", "education-savings push"]\n'
                "}"
            )
            dt = time.perf_counter() - t0
            cost = self._estimate_cost(SONNET_MODEL, len(query) // 4, len(stub) // 4)
            logger.info(
                f"MOCK_WEB model={SONNET_MODEL} in_toks={len(query)//4} "
                f"out_toks={len(stub)//4} cost_usd={cost:.6f} duration_s={dt:.3f}"
            )
            return LLMResponse(
                text=stub,
                input_tokens=len(query) // 4,
                output_tokens=len(stub) // 4,
                model=SONNET_MODEL,
                duration_s=dt,
                cost_usd=cost,
                mock=True,
            )

        async with self._sonnet_sem:
            client = _get_anthropic_client(self.settings.anthropic_api_key)
            timeout = self.settings.llm_timeout_seconds
            t0 = time.perf_counter()
            kwargs: dict = {
                "model": SONNET_MODEL,
                "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": query}],
                "tools": [{"type": "web_search_20250305", "name": "web_search"}],
            }
            resp = await asyncio.wait_for(
                client.messages.create(**kwargs), timeout=timeout
            )
            dt = time.perf_counter() - t0
            text = "".join(
                block.text for block in resp.content if getattr(block, "type", None) == "text"
            )
            in_toks = resp.usage.input_tokens
            out_toks = resp.usage.output_tokens
            cost = self._estimate_cost(SONNET_MODEL, in_toks, out_toks)
            logger.info(
                f"REAL_WEB model={SONNET_MODEL} in_toks={in_toks} out_toks={out_toks} "
                f"cost_usd={cost:.6f} duration_s={dt:.3f}"
            )
            return LLMResponse(
                text=text,
                input_tokens=in_toks,
                output_tokens=out_toks,
                model=SONNET_MODEL,
                duration_s=dt,
                cost_usd=cost,
                mock=False,
            )

    # --- internals ---

    async def _call(
        self,
        model: str,
        messages: list[dict],
        max_tokens: int,
        system: str | None,
    ) -> LLMResponse:
        log_path = self.settings.data_dir / "llm.log"
        logger = _get_logger(log_path)

        if not self.settings.use_real_llm:
            return await self._call_mock(model, messages, max_tokens, system, logger)

        return await self._call_real(model, messages, max_tokens, system, logger)

    async def _call_mock(
        self,
        model: str,
        messages: list[dict],
        max_tokens: int,
        system: str | None,
        logger: logging.Logger,
    ) -> LLMResponse:
        t0 = time.perf_counter()
        await asyncio.sleep(0.01)  # simulate a tiny bit of latency
        text = _mock.respond(system, messages, max_tokens)
        dt = time.perf_counter() - t0
        in_toks = sum(len(json.dumps(m)) for m in messages) // 4 + (len(system or "") // 4)
        out_toks = len(text) // 4
        cost = self._estimate_cost(model, in_toks, out_toks)
        logger.info(
            f"MOCK model={model} in_toks={in_toks} out_toks={out_toks} "
            f"cost_usd={cost:.6f} duration_s={dt:.3f}"
        )
        return LLMResponse(
            text=text,
            input_tokens=in_toks,
            output_tokens=out_toks,
            model=model,
            duration_s=dt,
            cost_usd=cost,
            mock=True,
        )

    async def _call_real(
        self,
        model: str,
        messages: list[dict],
        max_tokens: int,
        system: str | None,
        logger: logging.Logger,
    ) -> LLMResponse:
        client = _get_anthropic_client(self.settings.anthropic_api_key)
        timeout = self.settings.llm_timeout_seconds
        max_retries = self.settings.llm_max_retries
        last_exc: Exception | None = None

        for attempt in range(max_retries + 1):
            t0 = time.perf_counter()
            try:
                kwargs: dict = {"model": model, "max_tokens": max_tokens, "messages": messages}
                if system is not None:
                    kwargs["system"] = system
                resp = await asyncio.wait_for(client.messages.create(**kwargs), timeout=timeout)
                dt = time.perf_counter() - t0
                text = "".join(
                    block.text for block in resp.content if getattr(block, "type", None) == "text"
                )
                in_toks = resp.usage.input_tokens
                out_toks = resp.usage.output_tokens
                cost = self._estimate_cost(model, in_toks, out_toks)
                logger.info(
                    f"REAL model={model} in_toks={in_toks} out_toks={out_toks} "
                    f"cost_usd={cost:.6f} duration_s={dt:.3f} attempt={attempt + 1}"
                )
                return LLMResponse(
                    text=text,
                    input_tokens=in_toks,
                    output_tokens=out_toks,
                    model=model,
                    duration_s=dt,
                    cost_usd=cost,
                    mock=False,
                )
            except Exception as exc:  # noqa: BLE001 — we genuinely retry on anything API-level
                dt = time.perf_counter() - t0
                last_exc = exc
                logger.info(
                    f"REAL_FAIL model={model} attempt={attempt + 1} "
                    f"duration_s={dt:.3f} error={type(exc).__name__}: {exc}"
                )
                if attempt >= max_retries:
                    break
                # exponential backoff with jitter
                await asyncio.sleep((2**attempt) + random.random())

        assert last_exc is not None
        raise last_exc

    @staticmethod
    def _estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
        prices = PRICE_USD_PER_MTOK.get(model, {"input": 0.0, "output": 0.0})
        return (input_tokens * prices["input"] + output_tokens * prices["output"]) / 1_000_000


llm = LLMClient()
