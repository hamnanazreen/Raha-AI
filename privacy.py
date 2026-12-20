"""Privacy, consent, and security helpers for Raha-AI.

Design principles:
- Collect the minimum information needed to provide winter travel guidance.
- Keep all trip data and chat messages in temporary session memory only by default.
- Require explicit opt-in consent before personalizing chatbot responses with
  trip details or performing location-aware restaurant searches.
- Never store passwords, payment details, or unnecessary personal identifiers.
- Mask secrets and sanitize error messages before displaying or logging them.

Note: These controls implement privacy-by-design practices inside the app, but
they do NOT constitute legal certification (e.g. GDPR, CCPA, SOC 2) without
independent review and deployment-level controls.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, MutableMapping


# Keys in Streamlit session_state that hold user-entered or derived trip data.
USER_SESSION_KEYS = (
    "trip_profile",
    "prep_plan",
    "checked_items",
    "chat_history",
    "weather_cache",
    "food_results",
    "food_search_area",
    "privacy_consents",
    "pending_chat_prompt",
    "aws_status_result",
    "flash_success",
)

_SECRET_PATTERNS = [
    # AWS access key IDs (AKIA / ASIA / etc.)
    re.compile(r"\b(AKIA|ASIA|AROA|AIDA)[A-Z0-9]{16}\b"),
    # Generic api_key=... or token=... query parameters
    re.compile(r"([?&](?:apiKey|api_key|appid|key|token|secret)=)[^&\s]+", re.IGNORECASE),
    # Authorization headers
    re.compile(r"(Authorization\s*[:=]\s*Bearer\s+)[A-Za-z0-9._\-+/=]+", re.IGNORECASE),
]


@dataclass
class PrivacyConsents:
    """Explicit, reversible consent toggles stored only in session memory."""

    personalize_chatbot: bool = True
    allow_location_area_lookup: bool = False
    allow_external_weather_lookup: bool = True
    save_session_preferences_locally: bool = False
    extra_notes: str = field(default="", repr=False)

    def to_dict(self) -> dict[str, bool]:
        """Return consent flags as a plain dictionary."""
        return {
            "personalize_chatbot": self.personalize_chatbot,
            "allow_location_area_lookup": self.allow_location_area_lookup,
            "allow_external_weather_lookup": self.allow_external_weather_lookup,
            "save_session_preferences_locally": self.save_session_preferences_locally,
        }


DATA_INVENTORY: list[dict[str, str]] = [
    {
        "Data Item": "Destination & area name",
        "Why It Is Used": "Generate seasonal winter clothing, packing, and optional food suggestions.",
        "Where Stored": "Session memory only (cleared on refresh or button click).",
        "Required?": "Yes (for planning)",
    },
    {
        "Data Item": "Travel month, duration, cold tolerance & activities",
        "Why It Is Used": "Scale thermal counts, layering advice, and activity gear.",
        "Where Stored": "Session memory only.",
        "Required?": "Yes (for planning)",
    },
    {
        "Data Item": "Ask Raha chat messages",
        "Why It Is Used": "Provide conversational winter travel guidance in the current session.",
        "Where Stored": "Session memory only — NOT written to disk or database by default.",
        "Required?": "Optional",
    },
    {
        "Data Item": "Manual area / neighborhood for Food Near Me",
        "Why It Is Used": "Query a connected places API for real nearby restaurants when you opt in.",
        "Where Stored": "Session memory only; sent to the places API only if you consent.",
        "Required?": "Optional (consent-based)",
    },
    {
        "Data Item": "Precise GPS coordinates, passwords, payment details, legal IDs",
        "Why It Is Used": "Not needed by Raha-AI.",
        "Where Stored": "NEVER collected or stored.",
        "Required?": "No",
    },
]


PRIVACY_POLICY_SECTIONS: list[tuple[str, str]] = [
    (
        "1. Data Minimization",
        "Raha-AI only asks for non-identifying travel planning inputs such as destination, "
        "travel month, trip length, cold tolerance, and planned activities. It never requests "
        "your full name, phone number, email, government ID, passwords, or payment information.",
    ),
    (
        "2. Location Consent",
        "Precise GPS tracking is never performed. In Food Near Me, you can manually enter a "
        "city or neighborhood, and external places API lookups only happen after you turn on "
        "location-area lookup consent.",
    ),
    (
        "3. Chatbot Conversation Handling",
        "Ask Raha messages stay strictly in temporary browser/session memory during your visit. "
        "If Amazon Bedrock is connected in your AWS account, your question (and basic trip context "
        "only if personalization consent is enabled) is sent securely over HTTPS via boto3 to AWS "
        "Bedrock. Raha-AI does not save chat logs to a database or local file by default.",
    ),
    (
        "4. External APIs & Weather Lookups",
        "When enabled, destination names may be sent to Open-Meteo or OpenWeatherMap for weather "
        "forecasts, and optional restaurant searches may call Geoapify or OpenStreetMap. "
        "API keys are loaded from environment variables and never exposed in the UI or logs.",
    ),
    (
        "5. Your Deletion Controls",
        "Use the controls on the Privacy and Security page to clear your Ask Raha conversation, "
        "reset consent settings, or wipe all session travel data immediately.",
    ),
    (
        "6. Honest Compliance Notice",
        "Raha-AI applies privacy-by-design practices suitable for an educational/hackathon project. "
        "It does not claim full regulatory compliance (such as GDPR, CCPA, HIPAA, or SOC 2) without "
        "formal organizational policies, infrastructure hardening, and independent verification.",
    ),
]


def mask_secret(value: str, visible_chars: int = 4) -> str:
    """Safely mask a secret string for diagnostic display."""
    if not value:
        return "Not set"
    cleaned = value.strip()
    if len(cleaned) <= visible_chars:
        return "*" * len(cleaned)
    return f"{'*' * 8}{cleaned[-visible_chars:]}"


def sanitize_error_message(message: str) -> str:
    """Remove potential API keys, tokens, or AWS key IDs from error strings."""
    if not message:
        return "An unspecified error occurred."
    sanitized = str(message)
    for pattern in _SECRET_PATTERNS:
        if pattern.groups >= 1 and not pattern.pattern.startswith(r"\b(AKIA"):
            sanitized = pattern.sub(r"\1[REDACTED]", sanitized)
        else:
            sanitized = pattern.sub("[REDACTED_KEY]", sanitized)
    return sanitized


def ensure_privacy_consents(session_state: MutableMapping[str, Any]) -> PrivacyConsents:
    """Return the active PrivacyConsents object from session state, initializing if needed."""
    existing = session_state.get("privacy_consents")
    if isinstance(existing, PrivacyConsents):
        return existing
    consents = PrivacyConsents()
    session_state["privacy_consents"] = consents
    return consents


def clear_chat_history(session_state: MutableMapping[str, Any]) -> None:
    """Delete only the current session's Ask Raha conversation history."""
    session_state["chat_history"] = []
    session_state["pending_chat_prompt"] = None


def clear_food_search_data(session_state: MutableMapping[str, Any]) -> None:
    """Delete stored food search area and fetched results from session memory."""
    session_state.pop("food_results", None)
    session_state.pop("food_search_area", None)


def clear_session_data(session_state: MutableMapping[str, Any]) -> list[str]:
    """Delete all user-entered trip, chat, food, checkbox, and consent data from session memory.

    Returns the list of keys removed for transparent UI confirmation.
    """
    removed: list[str] = []
    for key in USER_SESSION_KEYS:
        if key in session_state:
            del session_state[key]
            removed.append(key)
    for key in [k for k in list(session_state.keys()) if str(k).startswith("chk_")]:
        del session_state[key]
        removed.append(str(key))
    return removed


def delete_saved_preferences(session_state: MutableMapping[str, Any]) -> bool:
    """Reset any saved preference flags and checklist states in session memory.

    Returns True if preferences were present and removed. No hidden disk files
    or database rows are created by default.
    """
    chk_keys = [k for k in list(session_state.keys()) if str(k).startswith("chk_")]
    had_prefs = bool(chk_keys) or any(
        key in session_state for key in ("trip_profile", "privacy_consents", "checked_items")
    )
    for key in ("trip_profile", "prep_plan", "checked_items", "privacy_consents"):
        session_state.pop(key, None)
    for key in chk_keys:
        session_state.pop(key, None)
    return had_prefs


def validate_destination_input(destination: str) -> tuple[bool, str]:
    """Validate manual destination entry to avoid empty or abusive input."""
    cleaned = (destination or "").strip()
    if not cleaned:
        return False, "Please enter a travel destination (for example: Kashmir, Manali, or Reykjavik)."
    if len(cleaned) < 2:
        return False, "Destination name must be at least 2 characters long."
    if len(cleaned) > 100:
        return False, "Destination name is too long (maximum 100 characters)."
    if not re.search(r"[A-Za-z]", cleaned):
        return False, "Please enter a valid place name containing letters."
    return True, cleaned


def validate_trip_duration(days: int) -> tuple[bool, str]:
    """Validate trip duration in days."""
    try:
        value = int(days)
    except (TypeError, ValueError):
        return False, "Trip duration must be a whole number of days."
    if value < 1:
        return False, "Trip duration must be at least 1 day."
    if value > 60:
        return False, "For realistic packing plans, please enter between 1 and 60 days."
    return True, ""
