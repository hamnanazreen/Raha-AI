"""Configuration and safe environment variable handling for Raha-AI.

Secrets are loaded strictly from environment variables (or an optional local
`.env` file that is excluded from version control via `.gitignore`).
This module never logs, prints, or returns raw credential values.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv

    load_dotenv(override=False)
except ImportError:
    # python-dotenv is optional at import time; environment variables still work.
    pass


APP_NAME = "Raha-AI"
APP_TAGLINE = "Your Intelligent Winter Travel Companion"
APP_VERSION = "1.0.0"
APP_SUBTITLE = "AWS Winter Hackathon Project"

MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]

COLD_TOLERANCE_LEVELS = ["Low", "Medium", "High"]

AVAILABLE_ACTIVITIES = [
    "Sightseeing",
    "Hiking",
    "Snow Activities",
    "Photography",
    "Local Markets & Cafes",
    "Skiing / Snowboarding",
]

DEFAULT_BEDROCK_MODEL_ID = "amazon.nova-lite-v1:0"
DEFAULT_AWS_REGION = "us-east-1"

REQUEST_TIMEOUT_SECONDS = 8


def _env_flag(name: str, default: bool = False) -> bool:
    """Parse a boolean flag from an environment variable safely."""
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class AppConfig:
    """Non-secret snapshot of runtime configuration and feature availability."""

    aws_region: str
    bedrock_model_id: str
    s3_bucket_configured: bool
    api_gateway_configured: bool
    openweather_configured: bool
    geoapify_configured: bool
    enable_live_weather: bool
    enable_live_places: bool
    enable_chat_persistence: bool

    @property
    def aws_credentials_env_present(self) -> bool:
        """True if common AWS credential env vars or profile are set."""
        return bool(
            os.getenv("AWS_ACCESS_KEY_ID")
            or os.getenv("AWS_PROFILE")
            or os.getenv("AWS_WEB_IDENTITY_TOKEN_FILE")
            or os.getenv("AWS_CONTAINER_CREDENTIALS_RELATIVE_URI")
        )


def get_config() -> AppConfig:
    """Build current runtime configuration without exposing secret values."""
    return AppConfig(
        aws_region=os.getenv("AWS_REGION")
        or os.getenv("AWS_DEFAULT_REGION")
        or DEFAULT_AWS_REGION,
        bedrock_model_id=os.getenv("AWS_BEDROCK_MODEL_ID") or DEFAULT_BEDROCK_MODEL_ID,
        s3_bucket_configured=bool(os.getenv("AWS_S3_BUCKET", "").strip()),
        api_gateway_configured=bool(os.getenv("RAHA_API_GATEWAY_URL", "").strip()),
        openweather_configured=bool(os.getenv("OPENWEATHER_API_KEY", "").strip()),
        geoapify_configured=bool(os.getenv("GEOAPIFY_API_KEY", "").strip()),
        enable_live_weather=_env_flag("ENABLE_LIVE_WEATHER", default=True),
        enable_live_places=_env_flag("ENABLE_LIVE_PLACES", default=True),
        enable_chat_persistence=_env_flag("ENABLE_CHAT_PERSISTENCE", default=False),
    )


def get_secret_env(name: str) -> str:
    """Retrieve a secret environment variable cleanly without caching it in UI."""
    return os.getenv(name, "").strip()
