"""Ask Raha — Intelligent Winter Travel Chatbot.

Architecture:
- Primary engine: Amazon Bedrock Converse API (via `aws_integration.py`) when
  real AWS credentials and model access are configured.
- Fallback engine: Clearly labeled deterministic local knowledge assistant for
  offline / non-AWS environments. Predefined answers are NEVER presented as
  generative AI.

Safety & Honesty Rules:
- Never diagnose medical conditions or offer dangerous medical advice.
- Never invent live weather temperatures, restaurant listings, ratings, prices,
  or unverified facts.
- Only personalize answers with trip profile details when the user has granted
  personalization consent.
"""

from __future__ import annotations

import math
import re
from typing import Any

from aws_integration import invoke_bedrock_chat
from recommendations import SEASONAL_PROFILES, _lookup_seasonal_profile


DEFAULT_FOLLOW_UPS = [
    "How should I layer my clothes?",
    "How many thermal sets should I pack for five days?",
    "Which shoes are suitable for snow?",
    "What precautions should first-time snow travellers take?",
]


def _build_system_prompt(trip_context: dict[str, Any] | None) -> str:
    """Build a concise, privacy-respecting system prompt for Amazon Bedrock."""
    base = (
        "You are Ask Raha, a friendly, practical winter travel companion for first-time "
        "cold-weather travelers. Explain clothing layering, packing counts, thermal wear, "
        "snow footwear, cold-weather safety, and warm food ideas in clear, simple language.\n"
        "Strict rules:\n"
        "- Never invent live weather temperatures, forecasts, restaurant names, ratings, prices, or addresses.\n"
        "- Never diagnose medical conditions or prescribe treatments. For severe symptoms like confusion, "
        "slurred speech, pale/waxy numb skin, or uncontrollable shivering, advise moving to warmth and "
        "seeking emergency medical care immediately.\n"
        "- Never claim you can book tickets, access GPS, or guarantee legal compliance.\n"
        "- If a question is unrelated to winter travel, politely explain your scope and offer winter help.\n"
        "- Keep answers concise, structured, and encouraging."
    )
    if trip_context:
        dest = trip_context.get("destination", "")
        month = trip_context.get("month", "")
        days = trip_context.get("trip_days", "")
        tol = trip_context.get("cold_tolerance", "")
        acts = ", ".join(trip_context.get("activities") or [])
        base += (
            f"\nUser-consented trip context (use gently to personalize): "
            f"Destination={dest}, Month={month}, Duration={days} days, "
            f"Cold tolerance={tol}, Activities={acts or 'General sightseeing'}."
        )
    return base


def _extract_day_count(text: str, default_days: int | None = None) -> int | None:
    """Parse numeric or word-form day counts from a user question."""
    match = re.search(r"\b(\d{1,2})\s*(?:day|days|night|nights)\b", text)
    if match:
        return max(1, min(60, int(match.group(1))))
    words = {
        "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        "a week": 7, "two weeks": 14,
    }
    for phrase, num in words.items():
        if re.search(rf"\b{re.escape(phrase)}\s*(?:day|days)?\b", text) and (
            phrase in {"a week", "two weeks"} or "day" in text or "night" in text or "pack" in text
        ):
            return num
    return default_days


def _local_fallback_answer(
    question: str,
    trip_context: dict[str, Any] | None = None,
) -> tuple[str, list[str]]:
    """Deterministic, clearly labeled local winter travel knowledge assistant."""
    q = (question or "").strip().lower()
    ctx = trip_context or {}
    ctx_dest = str(ctx.get("destination", "")).strip()
    ctx_month = str(ctx.get("month", "")).strip()
    ctx_days = ctx.get("trip_days")
    ctx_tol = str(ctx.get("cold_tolerance", "")).strip()

    # 1. Medical / severe cold symptoms — handle carefully without diagnosing
    medical_keywords = (
        "diagnos", "frostbite", "hypothermia", "medicine", "tablet", "pill",
        "prescription", "fever", "chest pain", "can't breathe", "unconscious",
        "excessively cold", "shivering", "numb", "blister", "freezing skin", "doctor",
    )
    if any(kw in q for kw in medical_keywords):
        if "excessively cold" in q or "shivering" in q or "numb" in q or "hypothermia" in q or "frostbite" in q:
            return (
                "**If you or someone else feels excessively cold, move to a warm, dry indoor space right away.**\n\n"
                "**Immediate safe steps:**\n"
                "- Swap out any damp socks, gloves, or base layers for dry clothing.\n"
                "- Warm up gradually with dry layers, blankets, and a warm non-alcoholic drink (avoid blazing heaters or very hot water directly on numb skin).\n"
                "- Do **not** rub pale or numb skin vigorously.\n\n"
                "**Seek urgent medical care / local emergency services** if there is uncontrollable shivering, confusion, slurred speech, extreme drowsiness, or hard/pale/waxy skin. "
                "*(I am a travel assistant and cannot diagnose medical conditions or provide medical treatment.)*",
                [
                    "How should I layer my clothes?",
                    "How do I protect myself from freezing temperatures?",
                    "What essentials should I carry?",
                ],
            )
        return (
            "I can share general cold-weather preparedness tips, but I **cannot diagnose medical conditions, "
            "prescribe medicines, or give medical treatment advice**. For personal health concerns, altitude issues, "
            "or severe cold symptoms, please consult a qualified doctor or local emergency medical services.",
            [
                "What should I do if I feel excessively cold?",
                "What essentials should I carry?",
                "What precautions should first-time snow travellers take?",
            ],
        )

    # 2. Live weather or restaurant listing honesty check
    if any(kw in q for kw in ("temperature right now", "live weather", "weather today", "forecast tomorrow", "current temp")):
        return (
            "I cannot fetch live weather directly inside this chat fallback without an active weather connection. "
            "Please check **My Winter Preparation** to see whether live weather (Open-Meteo / OpenWeatherMap) is "
            "currently reachable, or verify an official local forecast before traveling.\n\n"
            "I can happily share general **seasonal packing guidance** for your destination instead!",
            [
                "What should I wear in Kashmir in January?",
                "How should I layer my clothes?",
                "What essentials should I carry?",
            ],
        )

    if any(kw in q for kw in ("recommend a restaurant", "best restaurant", "nearby restaurant", "hotel address", "phone number", "exact price")):
        return (
            "I don't invent restaurant names, ratings, prices, or addresses. Please open the **Food Near Me** "
            "section to search verified places (when a places API is connected and you opt in to area lookup) "
            "or browse honest warm-meal suggestions filtered by Veg / Non-Veg preferences!",
            [
                "What should I eat during cold weather?",
                "What essentials should I carry?",
                "How should I layer my clothes?",
            ],
        )

    # 3. Greeting
    if re.fullmatch(r"(hi|hello|hey|namaste|good morning|good evening|hii+)[!. ]*", q):
        extra = (
            f" I see you're planning a trip to **{ctx_dest}**"
            + (f" in **{ctx_month}**" if ctx_month else "")
            + "."
            if ctx_dest
            else ""
        )
        return (
            f"Hello! I'm **Raha**, your winter travel companion.{extra} "
            "Ask me anything about layering, packing counts, thermal wear, snow shoes, cold-weather safety, or warm foods!",
            DEFAULT_FOLLOW_UPS,
        )

    # 4. Specific destination clothing question (e.g., Kashmir in January)
    matched_profile = _lookup_seasonal_profile(q)
    if matched_profile and any(kw in q for kw in ("wear", "pack", "cloth", "jacket", "cold", "snow", "january", "february", "december", "month", "trip", "visit")):
        return (
            f"**General Seasonal Packing Guide for {matched_profile.name}** *(not live weather)*:\n\n"
            f"- **Typical conditions:** {matched_profile.typical_conditions_note}\n"
            "- **Recommended layers:**\n"
            "  1. **Base:** Heavy/midweight merino or synthetic thermal top & bottom (skip cotton).\n"
            "  2. **Mid:** Warm polar fleece pullover or wool sweater.\n"
            "  3. **Outer:** Hooded, windproof, insulated down parka or heavy puffer.\n"
            "- **Extremities:** Waterproof insulated gloves/mittens (+ liner gloves), thick merino wool socks, ear-covering beanie, neck gaiter, and waterproof high-grip snow boots.\n"
            + (f"- **Altitude note:** {matched_profile.altitude_note}\n" if matched_profile.altitude_note else "")
            + (f"- **Tip:** {matched_profile.local_tip}" if matched_profile.local_tip else ""),
            [
                "How many thermal sets should I pack for five days?",
                "Is fleece enough for extreme cold?",
                "Which shoes are suitable for snow?",
            ],
        )

    # 5. Thermal set count
    if "thermal" in q and any(kw in q for kw in ("how many", "count", "number", "pack", "set", "days", "week")):
        days = _extract_day_count(q, int(ctx_days) if ctx_days else 5) or 5
        base_sets = min(5, max(2, math.ceil(days / 2)))
        low_tol_note = ""
        if ctx_tol == "Low":
            base_sets = min(6, base_sets + 1)
            low_tol_note = " (I added **+1 extra set** because your cold tolerance is set to Low.)"
        return (
            f"For a **{days}-day** winter trip, pack **{base_sets} thermal sets** (top + bottom){low_tol_note}.\n\n"
            "**Why this works well:**\n"
            "- You can alternate and air out sets overnight so you don't overpack.\n"
            "- **Merino wool** thermals resist odor well and dry cleanly overnight.\n"
            "- Always pack **one extra dry set** specifically for sleeping or unexpected snow dampness.\n"
            "- Tip: Wear thermals directly over dry undergarments (not over a cotton T-shirt).",
            [
                "How should I layer my clothes?",
                "What essentials should I carry?",
                "Is fleece enough for extreme cold?",
            ],
        )

    # 6. Fleece alone?
    if "fleece" in q:
        return (
            "**No — fleece alone is NOT enough for extreme cold or windy snow conditions.**\n\n"
            "Fleece is an excellent **Layer 2 (mid-layer)** because it traps warm air well and stays fairly breathable. "
            "However, wind cuts straight through regular fleece, and it offers little protection against falling snow or freezing rain.\n\n"
            "**Do this instead:**\n"
            "1. **Base layer:** Thermal top (merino or synthetic)\n"
            "2. **Mid layer:** Your fleece jacket\n"
            "3. **Outer shell:** Windproof & waterproof insulated parka/puffer",
            [
                "How should I layer my clothes?",
                "How do I protect myself from freezing temperatures?",
                "Which shoes are suitable for snow?",
            ],
        )

    # 7. Layering explanation
    if "layer" in q:
        return (
            "The **Three-Layer System** is the easiest way to stay warm without feeling bulky:\n\n"
            "1. **Base Layer (Wick):** Snug thermal top & bottom (merino wool or synthetic). Pulls sweat off your skin. *Avoid cotton.*\n"
            "2. **Mid Layer (Insulate):** Fleece pullover, sweater, or packable down liner. Traps body heat.\n"
            "3. **Outer Layer (Protect):** Windproof, waterproof insulated jacket or parka. Blocks wind, sleet, and snow.\n\n"
            "**Pro tip:** Unzip slightly when climbing stairs or walking uphill so you don't sweat inside your layers — damp skin chills quickly once you stop!",
            [
                "Is fleece enough for extreme cold?",
                "How many thermal sets should I pack for five days?",
                "Which shoes are suitable for snow?",
            ],
        )

    # 8. Cold-weather food (checked before generic "cold weather" rule)
    if re.search(r"\b(eat|food|meal|meals|soup|soups|drink|drinks|tea|beverage|beverages|breakfast|dinner|lunch)\b", q):
        return (
            "Warm, nourishing, easy-to-digest foods help keep your energy steady in cold weather:\n\n"
            "- **Hot soups & broths:** Vegetable/lentil soup, ginger-garlic soup, tomato soup, thukpa, or warm noodle/chicken broth.\n"
            "- **Balanced warm meals:** Dal/beans with rice or flatbread, hot stews, khichdi, porridge/oats with nuts.\n"
            "- **Warm drinks:** Ginger-honey tea, herbal tea, saffron/spiced tea (like Kashmiri Kahwa), warm water, or hot chocolate.\n"
            "- **On-the-go snacks:** Almonds, walnuts, dates, peanuts, or dark chocolate for quick energy.\n"
            "- **Reminder:** Drink plenty of warm fluids even if you don't feel thirsty, and avoid relying on alcohol to 'warm up.'\n\n"
            "Check the **Food Near Me** tab for dietary-filtered meal ideas and verified restaurant searches!",
            [
                "What essentials should I carry?",
                "What precautions should first-time snow travellers take?",
                "How do I protect myself from freezing temperatures?",
            ],
        )

    # 9. Shoes / boots for snow (word boundaries prevent matching 'prices', 'advice', etc.)
    if re.search(r"\b(shoe|shoes|boot|boots|footwear|sneaker|sneakers|slip|slippery|icy)\b", q):
        return (
            "For snow and icy streets, choose **waterproof, insulated winter boots** with **deep rubber lug soles** for traction.\n\n"
            "**Checklist when picking snow boots:**\n"
            "- **Waterproof outer** (leather, coated nylon, or sealed membrane) so melting snow stays out.\n"
            "- **Ankle support** for uneven snow paths and slush.\n"
            "- **Room for warm wool socks** — never jam thick socks into tight shoes, as tight boots restrict circulation and freeze toes faster.\n"
            "- **Avoid smooth canvas sneakers or flat leather dress shoes** — they soak through and slip easily.\n"
            "- Optional: pack lightweight clip-on **ice cleats (microspikes)** for icy pavements.",
            [
                "What precautions should first-time snow travellers take?",
                "How do I protect myself from freezing temperatures?",
                "What essentials should I carry?",
            ],
        )

    # 10. Protecting from freezing temperatures
    if any(kw in q for kw in ("freezing", "extreme cold", "protect", "frost", "wind chill", "cold weather")):
        return (
            "To protect yourself in freezing temperatures, focus on **blocking wind, staying dry, and covering extremities**:\n\n"
            "- **Core:** Full 3-layer stack with a hooded windproof parka/puffer.\n"
            "- **Hands:** Waterproof **mittens** (warmer than five-finger gloves) + thin touchscreen liner gloves.\n"
            "- **Feet:** Waterproof insulated boots + merino wool socks (keep a dry spare pair in your bag).\n"
            "- **Head, Face & Ears:** Double-layer beanie over ears + fleece neck gaiter/buff over nose and cheeks.\n"
            "- **Skin & Eyes:** Rich moisturizer, SPF lip balm, sunscreen, and UV sunglasses against snow glare.\n"
            "- **Habits:** Take warm indoor breaks regularly, drink warm water/tea, and keep your phone in an inner pocket so the battery lasts.",
            [
                "What should I do if I feel excessively cold?",
                "What should I eat during cold weather?",
                "What precautions should first-time snow travellers take?",
            ],
        )

    # 11. First-time snow traveler precautions
    if any(kw in q for kw in ("first-time", "first time", "precaution", "beginner", "advice", "snow travel", "tips")):
        return (
            "Here are essential precautions for **first-time snow travellers**:\n\n"
            "1. **Walk like a penguin on ice:** Short, flat-footed steps with weight centered over your front foot.\n"
            "2. **Break in new boots** a few days before your trip to prevent blisters.\n"
            "3. **Don't wear jeans in deep snow:** Denim absorbs moisture fast and turns icy cold — pick quick-dry or waterproof pants.\n"
            "4. **Protect electronics:** Cold drains phone batteries fast; carry a power bank inside your inner jacket pocket.\n"
            "5. **Plan for shorter daylight** and return from high mountain passes before dark.\n"
            "6. **Stay dry & hydrated:** Bring spare dry socks and swap out damp gloves quickly.",
            [
                "Which shoes are suitable for snow?",
                "What essentials should I carry?",
                "What should I do if I feel excessively cold?",
            ],
        )

    # 12. Essentials to carry
    if any(kw in q for kw in ("essential", "carry", "daypack", "must have", "must-have", "toiletries", "pack")):
        extra = f" tailored for **{ctx_dest}**" if ctx_dest else ""
        return (
            f"Must-carry **winter daypack essentials**{extra}:\n\n"
            "- **SPF lip balm & barrier moisturizer** (cold wind dries skin fast)\n"
            "- **Broad-spectrum sunscreen & UV sunglasses** (snow reflects strong UV)\n"
            "- **Extra dry wool socks & backup gloves** in a zip-lock bag\n"
            "- **Insulated thermos** with warm water or tea\n"
            "- **Power bank + charging cable** (kept in an inner warm pocket)\n"
            "- **Pocket tissues, hand sanitizer & air-activated hand warmers**\n"
            "- **Offline maps, emergency contacts, cash & dry snacks** (nuts/dates)",
            [
                "How many thermal sets should I pack for five days?",
                "What should I eat during cold weather?",
                "How should I layer my clothes?",
            ],
        )

    # 13. Trip-context generic "what should I wear"
    if any(kw in q for kw in ("what should i wear", "outfit", "dress")) and ctx_dest:
        return (
            f"Based on your active session trip (**{ctx_dest}**"
            + (f", {ctx_month}" if ctx_month else "")
            + (f", {ctx_tol} cold tolerance" if ctx_tol else "")
            + "), start with the **3-layer system**: merino/synthetic thermal base, fleece mid-layer, and windproof insulated outer jacket — "
            "plus waterproof boots, wool socks, beanie, neck buff, and gloves.\n\n"
            "Open **My Winter Preparation** and **Clothing and Layering Guide** for morning/afternoon/night outfits and activity-specific gear!",
            [
                "How should I layer my clothes?",
                "What essentials should I carry?",
                "What precautions should first-time snow travellers take?",
            ],
        )

    # 14. Unrelated / unsupported topics handled gracefully (word boundaries)
    winter_hint_pattern = (
        r"\b(winter|cold|snow|ice|icy|jacket|glove|gloves|sock|socks|thermal|thermals|"
        r"layer|layering|pack|packing|trip|travel|traveller|mountain|altitude|ski|hike|"
        r"hiking|boot|boots|hat|beanie|scarf|mitten|mittens|fleece|wool|raha|privacy|"
        r"kashmir|manali|shimla|ladakh|leh|reykjavik|banff|sapporo|zurich|tromso)\b"
    )
    if not re.search(winter_hint_pattern, q):
        return (
            "I'm **Ask Raha**, focused specifically on **winter travel preparation, clothing, layering, packing, cold-weather safety, and warm food ideas**.\n\n"
            "I don't have verified information on that topic, so I won't guess! Try asking me one of the winter questions below:",
            DEFAULT_FOLLOW_UPS,
        )

    # 15. General helpful fallback for winter-adjacent queries
    return (
        "Great winter travel question! For any cold destination, the safest baseline is:\n"
        "- **3-layer clothing:** Thermal base (no cotton) + fleece mid-layer + windproof insulated outer shell.\n"
        "- **Dry extremities:** Waterproof grip boots, merino wool socks, ear-covering beanie, neck gaiter, and insulated gloves.\n"
        "- **Smart habits:** Carry a thermos, lip balm, sunscreen, spare dry socks, and a warm-pocket power bank.\n\n"
        "For detailed day-by-day tips, explore **My Winter Preparation** or try a more specific question below!",
        DEFAULT_FOLLOW_UPS,
    )


def ask_raha(
    question: str,
    history: list[dict[str, str]] | None = None,
    trip_context: dict[str, Any] | None = None,
    prefer_bedrock: bool = True,
) -> dict[str, Any]:
    """Generate a response from Amazon Bedrock (when available) or local fallback.

    Always labels the exact engine used honestly so predefined responses are
    never represented as generative AI.
    """
    cleaned = (question or "").strip()
    if not cleaned:
        return {
            "reply": "Please type a winter travel question — for example, *\"How should I layer my clothes?\"*",
            "source": "validation",
            "source_label": "Input Prompt",
            "follow_ups": DEFAULT_FOLLOW_UPS,
            "error_note": "",
        }
    if len(cleaned) > 1000:
        return {
            "reply": "Please keep your question under 1,000 characters so I can give you a focused answer.",
            "source": "validation",
            "source_label": "Input Validation",
            "follow_ups": DEFAULT_FOLLOW_UPS,
            "error_note": "",
        }

    error_note = ""
    if prefer_bedrock:
        system_prompt = _build_system_prompt(trip_context)
        bedrock_res = invoke_bedrock_chat(
            user_message=cleaned,
            system_prompt=system_prompt,
            history=history,
        )
        if bedrock_res.get("ok"):
            return {
                "reply": bedrock_res["text"],
                "source": "aws_bedrock",
                "source_label": f"Amazon Bedrock ({bedrock_res.get('model_id', 'configured model')})",
                "follow_ups": DEFAULT_FOLLOW_UPS[:3],
                "error_note": "",
            }
        error_note = bedrock_res.get("error", "")

    reply, follow_ups = _local_fallback_answer(cleaned, trip_context=trip_context)
    return {
        "reply": reply,
        "source": "local_fallback",
        "source_label": "Local Fallback Guide (Rule-Based — Not Generative AI)",
        "follow_ups": follow_ups,
        "error_note": error_note,
    }


def get_suggested_questions() -> list[str]:
    """Return starter questions matching common first-time winter traveler needs."""
    return [
        "What should I wear in Kashmir in January?",
        "How many thermal sets should I pack for five days?",
        "Is fleece enough for extreme cold?",
        "How do I protect myself from freezing temperatures?",
        "Which shoes are suitable for snow?",
        "How should I layer my clothes?",
        "What should I eat during cold weather?",
        "What precautions should first-time snow travellers take?",
        "What should I do if I feel excessively cold?",
        "What essentials should I carry?",
    ]
