"""Personalized winter preparation, layering, packing, and safety engine for Raha-AI.

Honesty & Verification Rules:
- Live weather is fetched ONLY from a verified external API (OpenWeatherMap when
  OPENWEATHER_API_KEY is configured, or Open-Meteo public forecast API when
  internet access is enabled and reachable).
- If no live weather source succeeds, Raha-AI falls back to clearly labeled
  *general seasonal guidance* and never invents live temperatures or forecasts.
"""

from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass
from typing import Any

import requests

from config import REQUEST_TIMEOUT_SECONDS, get_config, get_secret_env
from privacy import sanitize_error_message


@dataclass(frozen=True)
class SeasonalProfile:
    """General seasonal winter characteristics (NOT live weather)."""

    name: str
    region: str
    peak_winter_months: tuple[str, ...]
    shoulder_months: tuple[str, ...]
    peak_tier: str  # "extreme" | "very_cold" | "cold" | "mild_cool"
    shoulder_tier: str
    off_season_tier: str
    typical_conditions_note: str
    altitude_note: str = ""
    local_tip: str = ""


# Curated seasonal guidance profiles for common winter destinations.
# We avoid claiming exact live temperatures — only general seasonal conditions.
SEASONAL_PROFILES: dict[str, SeasonalProfile] = {
    "kashmir": SeasonalProfile(
        name="Kashmir (Srinagar / Gulmarg / Pahalgam)",
        region="Jammu & Kashmir, India",
        peak_winter_months=("December", "January", "February"),
        shoulder_months=("November", "March"),
        peak_tier="extreme",
        shoulder_tier="very_cold",
        off_season_tier="mild_cool",
        typical_conditions_note="Sub-freezing nights, heavy snowfall in Gulmarg/Pahalgam, dry biting cold during Chillai Kalan (late Dec–Jan).",
        altitude_note="Gulmarg sits around 2,650 m (higher at Apharwat); acclimatize slowly and stay hydrated.",
        local_tip="Consider a local wool Pheran as an extra outer layer and ask about snow-chain transport for mountain roads.",
    ),
    "gulmarg": SeasonalProfile(
        name="Gulmarg",
        region="Jammu & Kashmir, India",
        peak_winter_months=("December", "January", "February"),
        shoulder_months=("November", "March", "April"),
        peak_tier="extreme",
        shoulder_tier="very_cold",
        off_season_tier="cold",
        typical_conditions_note="Heavy snow cover, sub-zero wind chill on ski slopes and gondola stations.",
        altitude_note="Gondola Phase 2 reaches high altitude where winds are much sharper and temperatures drop quickly.",
        local_tip="Renting heavy snow boots or ski suits locally can save luggage space; bring your own fresh thermal base layers and socks.",
    ),
    "manali": SeasonalProfile(
        name="Manali / Solang Valley",
        region="Himachal Pradesh, India",
        peak_winter_months=("December", "January", "February"),
        shoulder_months=("November", "March"),
        peak_tier="very_cold",
        shoulder_tier="cold",
        off_season_tier="mild_cool",
        typical_conditions_note="Snowfall common in Solang/Atal Tunnel side; chilly damp evenings in town and icy morning roads.",
        altitude_note="Higher passes (Rohtang/Atal Tunnel corridor) are noticeably colder and windier than Manali town.",
        local_tip="Layer flexibly — sunny afternoons can feel mild while shade and night temperatures drop sharply.",
    ),
    "shimla": SeasonalProfile(
        name="Shimla / Kufri",
        region="Himachal Pradesh, India",
        peak_winter_months=("December", "January", "February"),
        shoulder_months=("November", "March"),
        peak_tier="cold",
        shoulder_tier="mild_cool",
        off_season_tier="mild_cool",
        typical_conditions_note="Crisp mountain air, occasional snowfall in peak winter, frosty mornings and evenings.",
        altitude_note="Hilly pedestrian lanes can become slippery with black ice after sunset.",
        local_tip="Comfortable, high-grip walking boots matter more than expedition-grade bulk in town.",
    ),
    "leh": SeasonalProfile(
        name="Leh / Ladakh",
        region="Ladakh, India",
        peak_winter_months=("November", "December", "January", "February", "March"),
        shoulder_months=("October", "April"),
        peak_tier="extreme",
        shoulder_tier="very_cold",
        off_season_tier="cold",
        typical_conditions_note="Harsh high-altitude arid winter, intense UV sunlight during the day, severe overnight freezes.",
        altitude_note="Leh is above 3,500 m. Rest on day one, avoid exertion, drink water, and monitor altitude symptoms.",
        local_tip="Carry strong UV sunglasses, lip balm, and thick moisturizer — the dry air dries skin and lips fast.",
    ),
    "spiti": SeasonalProfile(
        name="Spiti Valley",
        region="Himachal Pradesh, India",
        peak_winter_months=("November", "December", "January", "February", "March"),
        shoulder_months=("October", "April"),
        peak_tier="extreme",
        shoulder_tier="very_cold",
        off_season_tier="cold",
        typical_conditions_note="Remote high-altitude cold desert winter with strong winds, snowed-in stretches, and limited heating.",
        altitude_note="High altitude requires careful acclimatization and conservative daily travel plans.",
        local_tip="Pack power banks inside your inner jacket pocket so batteries stay warm; carry extra cash and dry snacks.",
    ),
    "sikkim": SeasonalProfile(
        name="Sikkim (Gangtok / Lachung / Nathula)",
        region="Sikkim, India",
        peak_winter_months=("December", "January", "February"),
        shoulder_months=("November", "March", "April"),
        peak_tier="very_cold",
        shoulder_tier="cold",
        off_season_tier="mild_cool",
        typical_conditions_note="Cool in Gangtok, freezing with heavy snow and sharp winds around Lachung, Yumthang, and Nathula Pass.",
        altitude_note="Day trips from Gangtok to high passes can jump rapidly in elevation and cold severity.",
        local_tip="Keep a windproof shell handy even on bright days — mountain gusts cut straight through knits.",
    ),
    "auli": SeasonalProfile(
        name="Auli",
        region="Uttarakhand, India",
        peak_winter_months=("December", "January", "February"),
        shoulder_months=("November", "March"),
        peak_tier="very_cold",
        shoulder_tier="cold",
        off_season_tier="mild_cool",
        typical_conditions_note="Snow-covered slopes, crisp sunny afternoons, cold windy evenings and mornings.",
        altitude_note="Chairlift/ropeway rides feel significantly colder due to wind chill.",
        local_tip="Wear goggles or dark polarized sunglasses to reduce glare off bright snow.",
    ),
    "darjeeling": SeasonalProfile(
        name="Darjeeling",
        region="West Bengal, India",
        peak_winter_months=("December", "January", "February"),
        shoulder_months=("November", "March"),
        peak_tier="cold",
        shoulder_tier="mild_cool",
        off_season_tier="mild_cool",
        typical_conditions_note="Misty damp mornings, very cold Tiger Hill pre-dawn viewpoints, mild sunlit middays.",
        local_tip="Early-morning sunrise trips need full gloves, beanie, and a windproof layer even if midday feels pleasant.",
    ),
    "nainital": SeasonalProfile(
        name="Nainital / Mussoorie",
        region="Uttarakhand, India",
        peak_winter_months=("December", "January", "February"),
        shoulder_months=("November", "March"),
        peak_tier="cold",
        shoulder_tier="mild_cool",
        off_season_tier="mild_cool",
        typical_conditions_note="Cold nights and brisk winds around lakes and ridges; occasional winter frost or light snow.",
        local_tip="A warm fleece + packable down jacket + beanie covers most town walks comfortably.",
    ),
    "reykjavik": SeasonalProfile(
        name="Reykjavik & South Coast",
        region="Iceland",
        peak_winter_months=("November", "December", "January", "February", "March"),
        shoulder_months=("October", "April"),
        peak_tier="very_cold",
        shoulder_tier="cold",
        off_season_tier="cold",
        typical_conditions_note="Short daylight hours, wet snow/sleet, strong coastal winds, and frequent Northern Lights nights.",
        local_tip="Windproof + waterproof outer layers matter even more than ultra-thick bulk because gusts and sleet are common.",
    ),
    "tromso": SeasonalProfile(
        name="Tromsø",
        region="Norway",
        peak_winter_months=("November", "December", "January", "February", "March"),
        shoulder_months=("October", "April"),
        peak_tier="extreme",
        shoulder_tier="very_cold",
        off_season_tier="cold",
        typical_conditions_note="Arctic winter conditions, polar night in mid-winter, snow, icy pavements, and long aurora waits outdoors.",
        local_tip="Bring clip-on ice cleats (microspikes) for walking on slick city sidewalks and extra toe warmers for aurora tours.",
    ),
    "banff": SeasonalProfile(
        name="Banff National Park",
        region="Alberta, Canada",
        peak_winter_months=("December", "January", "February"),
        shoulder_months=("November", "March", "April"),
        peak_tier="extreme",
        shoulder_tier="very_cold",
        off_season_tier="cold",
        typical_conditions_note="Dry Rocky Mountain cold, frozen lakes, deep snow, and occasional severe cold snaps.",
        local_tip="Dress in breathable wool/synthetic layers and use a buff over your nose and mouth on brisk lake walks.",
    ),
    "zurich": SeasonalProfile(
        name="Zurich / Swiss Alps",
        region="Switzerland",
        peak_winter_months=("December", "January", "February"),
        shoulder_months=("November", "March"),
        peak_tier="very_cold",
        shoulder_tier="cold",
        off_season_tier="mild_cool",
        typical_conditions_note="Cold damp city air in valleys; snowy sub-zero conditions on alpine rail trips and mountain peaks.",
        local_tip="Smart-casual insulated boots work well in cities while still handling slush and mountain excursion platforms.",
    ),
    "sapporo": SeasonalProfile(
        name="Sapporo / Hokkaido",
        region="Japan",
        peak_winter_months=("December", "January", "February"),
        shoulder_months=("November", "March"),
        peak_tier="very_cold",
        shoulder_tier="cold",
        off_season_tier="mild_cool",
        typical_conditions_note="Heavy powder snow, cold winds, icy crosswalks, and strongly heated indoor spaces.",
        local_tip="Easy-to-remove outer layers help you avoid overheating inside trains, shops, and ramen restaurants.",
    ),
    "aspen": SeasonalProfile(
        name="Aspen",
        region="Colorado, USA",
        peak_winter_months=("December", "January", "February"),
        shoulder_months=("November", "March", "April"),
        peak_tier="extreme",
        shoulder_tier="very_cold",
        off_season_tier="cold",
        typical_conditions_note="Cold dry mountain winter with frequent snow, strong sun, and frigid lift rides.",
        altitude_note="Town is above 2,400 m; drink extra water and apply broad-spectrum sunscreen daily.",
        local_tip="Mittens generally keep fingers warmer than five-finger gloves during long cold outdoor stretches.",
    ),
    "queenstown": SeasonalProfile(
        name="Queenstown",
        region="New Zealand (Southern Hemisphere)",
        peak_winter_months=("June", "July", "August"),
        shoulder_months=("May", "September"),
        peak_tier="very_cold",
        shoulder_tier="cold",
        off_season_tier="mild_cool",
        typical_conditions_note="Southern Hemisphere winter peaks June–August with crisp sunny days, frosty mornings, and alpine snowfall.",
        local_tip="Remember seasons are flipped relative to the Northern Hemisphere — pack heavy layers in June–August.",
    ),
}

# Aliases mapping common search keywords to curated profile keys
_DESTINATION_ALIASES: dict[str, str] = {
    "srinagar": "kashmir",
    "pahalgam": "kashmir",
    "sonamarg": "kashmir",
    "jammu": "kashmir",
    "solang": "manali",
    "rohtang": "manali",
    "kasol": "manali",
    "kufri": "shimla",
    "ladakh": "leh",
    "kaza": "spiti",
    "gangtok": "sikkim",
    "lachung": "sikkim",
    "nathula": "sikkim",
    "yumthang": "sikkim",
    "mussoorie": "nainital",
    "iceland": "reykjavik",
    "norway": "tromso",
    "switzerland": "zurich",
    "interlaken": "zurich",
    "zermatt": "zurich",
    "hokkaido": "sapporo",
    "canada": "banff",
    "calgary": "banff",
}

SEVERITY_LABELS: dict[str, str] = {
    "extreme": "Severe / Extreme Cold",
    "very_cold": "Very Cold / Likely Snow",
    "cold": "Cold Winter Conditions",
    "mild_cool": "Cool / Light Winter",
}

SEVERITY_ORDER = ["mild_cool", "cold", "very_cold", "extreme"]

SOUTHERN_HEMISPHERE_HINTS = (
    "new zealand",
    "queenstown",
    "australia",
    "patagonia",
    "ushuaia",
    "bariloche",
    "chile",
    "argentina",
    "melbourne",
    "tasmania",
    "cape town",
)

NORTHERN_WINTER_PEAK = {"December", "January", "February"}
NORTHERN_SHOULDER = {"November", "March"}
SOUTHERN_WINTER_PEAK = {"June", "July", "August"}
SOUTHERN_SHOULDER = {"May", "September"}


def _lookup_seasonal_profile(destination: str) -> SeasonalProfile | None:
    """Match user-entered destination against curated seasonal profiles."""
    text = (destination or "").strip().lower()
    if not text:
        return None
    for key, profile in SEASONAL_PROFILES.items():
        if key in text:
            return profile
    for alias, target_key in _DESTINATION_ALIASES.items():
        if alias in text:
            return SEASONAL_PROFILES[target_key]
    return None


def _base_severity_for_trip(destination: str, month: str) -> tuple[str, SeasonalProfile | None]:
    """Estimate general seasonal severity tier without fabricating temperatures."""
    profile = _lookup_seasonal_profile(destination)
    if profile:
        if month in profile.peak_winter_months:
            return profile.peak_tier, profile
        if month in profile.shoulder_months:
            return profile.shoulder_tier, profile
        return profile.off_season_tier, profile

    lowered = destination.lower()
    if any(hint in lowered for hint in SOUTHERN_HEMISPHERE_HINTS):
        if month in SOUTHERN_WINTER_PEAK:
            return "cold", None
        if month in SOUTHERN_SHOULDER:
            return "mild_cool", None
        return "mild_cool", None

    if month in NORTHERN_WINTER_PEAK:
        return "cold", None
    if month in NORTHERN_SHOULDER:
        return "mild_cool", None
    return "mild_cool", None


def _adjust_severity_for_tolerance(base_tier: str, cold_tolerance: str) -> str:
    """Adjust effective warmth tier based on personal cold tolerance."""
    idx = SEVERITY_ORDER.index(base_tier)
    if cold_tolerance == "Low":
        idx = min(len(SEVERITY_ORDER) - 1, idx + 1)
    elif cold_tolerance == "High":
        idx = max(0, idx - 1)
    return SEVERITY_ORDER[idx]


def fetch_verified_weather(destination: str) -> dict[str, Any]:
    """Fetch current weather from a verified API if enabled and reachable.

    Checks OpenWeatherMap first (when OPENWEATHER_API_KEY is configured), then
    Open-Meteo (free public geocoding + current forecast API). Never fabricates
    temperatures or claims live data on failure.
    """
    cfg = get_config()
    if not cfg.enable_live_weather:
        return {
            "available": False,
            "source": "disabled",
            "message": "Live weather lookups are disabled in configuration. Showing general seasonal guidance.",
        }

    query = (destination or "").strip()
    if not query:
        return {
            "available": False,
            "source": "none",
            "message": "Enter a destination to check verified weather.",
        }

    # Option 1: OpenWeatherMap (if API key configured)
    owm_key = get_secret_env("OPENWEATHER_API_KEY")
    if owm_key:
        try:
            resp = requests.get(
                "https://api.openweathermap.org/data/2.5/weather",
                params={"q": query, "appid": owm_key, "units": "metric"},
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            if resp.status_code == 200:
                data = resp.json()
                main = data.get("main", {})
                wind = data.get("wind", {})
                weather_list = data.get("weather", [{}])
                return {
                    "available": True,
                    "source": "OpenWeatherMap API",
                    "location_name": f"{data.get('name', query)}, {data.get('sys', {}).get('country', '')}".strip(", "),
                    "temperature_c": main.get("temp"),
                    "feels_like_c": main.get("feels_like"),
                    "humidity_pct": main.get("humidity"),
                    "wind_kmh": round(float(wind.get("speed", 0)) * 3.6, 1) if wind.get("speed") is not None else None,
                    "condition": weather_list[0].get("description", "Unknown").title(),
                    "note": "Current live weather observation (may differ from your chosen travel month).",
                }
            return {
                "available": False,
                "source": "OpenWeatherMap API",
                "message": sanitize_error_message(
                    f"Weather service returned status {resp.status_code}. Showing general seasonal guidance instead."
                ),
            }
        except requests.RequestException as exc:
            return {
                "available": False,
                "source": "OpenWeatherMap API",
                "message": sanitize_error_message(
                    f"Unable to reach OpenWeatherMap ({exc}). Showing general seasonal guidance instead."
                ),
            }

    # Option 2: Open-Meteo (free, no API key required)
    try:
        geo_resp = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": query, "count": 1, "language": "en", "format": "json"},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        geo_resp.raise_for_status()
        results = geo_resp.json().get("results") or []
        if not results:
            return {
                "available": False,
                "source": "Open-Meteo",
                "message": f"No live weather station match found for '{query}'. Showing general seasonal guidance.",
            }
        place = results[0]
        lat = place["latitude"]
        lon = place["longitude"]

        weather_resp = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code",
            },
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        weather_resp.raise_for_status()
        current = weather_resp.json().get("current", {})
        if "temperature_2m" not in current:
            return {
                "available": False,
                "source": "Open-Meteo",
                "message": "Weather response did not include current temperature. Showing general seasonal guidance.",
            }
        return {
            "available": True,
            "source": "Open-Meteo API",
            "location_name": ", ".join(
                p for p in [place.get("name"), place.get("admin1"), place.get("country")] if p
            ),
            "temperature_c": current.get("temperature_2m"),
            "feels_like_c": current.get("apparent_temperature"),
            "humidity_pct": current.get("relative_humidity_2m"),
            "wind_kmh": current.get("wind_speed_10m"),
            "condition": _wmo_code_label(current.get("weather_code")),
            "note": "Current live weather observation (always re-check forecasts closer to your travel month).",
        }
    except requests.RequestException:
        return {
            "available": False,
            "source": "Open-Meteo",
            "message": "Live weather API is currently unreachable (offline or blocked network). Showing general seasonal guidance instead.",
        }


def _wmo_code_label(code: Any) -> str:
    """Translate Open-Meteo WMO weather codes into simple readable labels."""
    mapping = {
        0: "Clear sky",
        1: "Mainly clear",
        2: "Partly cloudy",
        3: "Overcast",
        45: "Foggy",
        48: "Rime fog",
        51: "Light drizzle",
        53: "Moderate drizzle",
        55: "Dense drizzle",
        61: "Light rain",
        63: "Moderate rain",
        65: "Heavy rain",
        71: "Light snow",
        73: "Moderate snow",
        75: "Heavy snow",
        77: "Snow grains",
        80: "Rain showers",
        85: "Snow showers",
        86: "Heavy snow showers",
        95: "Thunderstorm",
    }
    try:
        return mapping.get(int(code), "Variable conditions")
    except (TypeError, ValueError):
        return "Variable conditions"


def get_three_layer_guide() -> list[dict[str, str]]:
    """Return educational details for the three-layer winter clothing system."""
    return [
        {
            "layer": "Layer 1 — Base Layer (Thermal / Moisture-Wicking)",
            "purpose": "Sits directly against your skin to pull sweat away and keep your body dry.",
            "recommended_fabrics": "Merino wool, polyester/polypropylene synthetic thermals, or blended thermal knits.",
            "avoid": "Cotton! Cotton traps sweat and cools your body rapidly once you stop walking.",
            "fit_tip": "Should fit snug (like a second skin) without squeezing or restricting blood circulation.",
        },
        {
            "layer": "Layer 2 — Mid Layer (Insulation)",
            "purpose": "Traps warm air close to your body so heat does not escape.",
            "recommended_fabrics": "Polar fleece, lightweight down/synthetic puffy liner, merino sweater, or micro-fleece.",
            "avoid": "Overly bulky rigid layers that leave no room for air pockets or an outer jacket.",
            "fit_tip": "In extreme cold, stack a fleece pullover under a packable down liner for extra warmth.",
        },
        {
            "layer": "Layer 3 — Outer Layer (Weather Shell / Coat)",
            "purpose": "Blocks wind, falling snow, sleet, and rain while letting trapped moisture escape.",
            "recommended_fabrics": "Windproof & waterproof down parka, insulated ski shell, or 3-in-1 hardshell jacket.",
            "avoid": "Thin fashion denim jackets, wool coats without wind lining, or non-waterproof hoodies in snow.",
            "fit_tip": "Buy slightly roomy so your base and mid layers fit comfortably without compressing the insulation.",
        },
    ]


def get_thermal_usage_tips() -> list[str]:
    """Practical guidance on how to wear and care for thermal wear."""
    return [
        "Wear thermal tops and bottoms directly over dry undergarments (skip cotton T-shirts underneath).",
        "Tuck your thermal top into your thermal bottoms to seal out drafts around your lower back.",
        "Change out of damp thermals as soon as you reach your hotel — staying dry keeps you warm.",
        "Use lighter-weight thermals for active hiking so you don't overheat, and mid/heavyweight thermals for sightseeing or night walks.",
        "Merino wool naturally resists odor and can often be aired out overnight and re-worn once between washes.",
        "Never leave thermals on a blazing heater to dry at close range; air-dry them overnight in a warm room.",
    ]


def get_extremity_protection_guide(effective_tier: str) -> list[dict[str, str]]:
    """Recommendations for protecting hands, feet, face, and ears."""
    heavy = effective_tier in {"very_cold", "extreme"}
    return [
        {
            "area": "Hands",
            "recommendation": (
                "Waterproof insulated mittens (warmer than gloves) with thin touchscreen liner gloves underneath."
                if heavy
                else "Fleece or wind-resistant insulated gloves; carry backup dry gloves if playing in snow."
            ),
            "tip": "Avoid exposing bare fingers to cold metal or snow for long while taking photos.",
        },
        {
            "area": "Feet",
            "recommendation": (
                "Waterproof insulated snow boots with deep rubber tread + merino wool socks (carry an extra dry pair in your daypack)."
                if heavy
                else "Ankle-high waterproof hiking or walking boots with warm wool-blend socks."
            ),
            "tip": "Never jam two thick socks into tight shoes — restricted blood flow makes toes colder faster.",
        },
        {
            "area": "Face & Neck",
            "recommendation": (
                "Windproof neck gaiter / fleece buff or balaclava, UV sunglasses or snow goggles, rich barrier moisturizer, and SPF lip balm."
                if heavy
                else "Warm knit scarf or neck buff, hydrating moisturizer, and SPF lip balm."
            ),
            "tip": "Snow reflects strong UV sunlight even on cloudy days; protect lips and cheeks from windburn.",
        },
        {
            "area": "Head & Ears",
            "recommendation": (
                "Double-layer wool or fleece-lined beanie that fully covers both ears (plus a jacket hood in wind)."
                if heavy
                else "Snug knit beanie or fleece earband covering your ears completely."
            ),
            "tip": "Keep your beanie dry; a damp hat loses insulation rapidly in cold breezes.",
        },
    ]


def _core_clothing_recommendations(effective_tier: str) -> dict[str, dict[str, str]]:
    """Tailor the five core clothing categories by effective cold tier."""
    if effective_tier == "extreme":
        return {
            "Thermal Wear": {
                "item": "Heavyweight Merino Wool or Synthetic Thermal Sets (240–300 gsm)",
                "why": "Maximum heat retention against sub-zero air while wicking sweat away from your skin.",
            },
            "Jackets": {
                "item": "Insulated Waterproof Down Parka (hooded, windproof, thigh-length) + Mid-weight Fleece",
                "why": "Fleece alone is not enough in extreme cold — a windproof insulated outer shell blocks freezing gusts.",
            },
            "Gloves": {
                "item": "Waterproof Insulated Mittens + Thin Liner Gloves",
                "why": "Mittens keep fingers together to retain body heat; liners let you use phones or zippers safely.",
            },
            "Socks": {
                "item": "Thick Merino Wool Crew or Over-Calf Winter Socks",
                "why": "Insulates feet even if slightly damp and cushions ankles inside heavy winter boots.",
            },
            "Footwear": {
                "item": "Insulated Waterproof Snow Boots (deep lug sole, rated for sub-zero snow)",
                "why": "Prevents cold seepage from slush/snow and reduces slipping on icy paths.",
            },
        }
    if effective_tier == "very_cold":
        return {
            "Thermal Wear": {
                "item": "Mid-to-Heavyweight Merino or Synthetic Thermal Sets (200–250 gsm)",
                "why": "Dependable core warmth for snowy sightseeing and chilly evenings without overheating indoors.",
            },
            "Jackets": {
                "item": "Windproof Insulated Puffer / Down Jacket + Polar Fleece Mid-Layer",
                "why": "Flexible combination that handles snow showers, wind chill, and indoor transitions.",
            },
            "Gloves": {
                "item": "Waterproof Insulated Gloves (or mittens for sensitive hands) + Liner Gloves",
                "why": "Blocks wet snow while maintaining dexterity for cameras and bags.",
            },
            "Socks": {
                "item": "Medium-to-Thick Merino Wool Socks",
                "why": "Keeps feet dry, warm, and blister-free through long cold walks.",
            },
            "Footwear": {
                "item": "Waterproof Insulated Ankle Boots with Anti-Slip Tread",
                "why": "Protects from melting slush and offers traction on packed snow.",
            },
        }
    if effective_tier == "cold":
        return {
            "Thermal Wear": {
                "item": "Lightweight-to-Midweight Thermal Top & Bottom (150–200 gsm)",
                "why": "Adds reliable hidden warmth under everyday pants and sweaters on brisk days.",
            },
            "Jackets": {
                "item": "Packable Down/Synthetic Puffer Jacket or Windproof 3-in-1 Jacket + Fleece",
                "why": "Warm enough for frosty mornings and easily layered off during sunny afternoons.",
            },
            "Gloves": {
                "item": "Wind-Resistant Fleece or Softshell Touchscreen Gloves",
                "why": "Protects fingers from cold breezes and morning chill.",
            },
            "Socks": {
                "item": "Warm Wool-Blend Winter Socks",
                "why": "More insulating and breathable than cotton socks during full-day sightseeing.",
            },
            "Footwear": {
                "item": "Waterproof Hiking Boots or Sturdy High-Grip Sneakers",
                "why": "Handles damp pavements, dew, and chilly mountain stone steps.",
            },
        }
    return {
        "Thermal Wear": {
            "item": "Lightweight Breathable Thermal Top (optional thermal bottoms for cold nights)",
            "why": "Useful backup warmth for windy viewpoints, early mornings, or evening outings.",
        },
        "Jackets": {
            "item": "Light Insulated Puffer or Softshell Windbreaker + Zip Fleece",
            "why": "Easy to carry and layer as temperatures drop after sunset.",
        },
        "Gloves": {
            "item": "Light Knit or Thin Fleece Gloves",
            "why": "Great for early-morning rides, hill viewpoints, and breezy evenings.",
        },
        "Socks": {
            "item": "Breathable Crew or Light Merino Socks",
            "why": "Comfortable across mild daytime walks and cooler nights.",
        },
        "Footwear": {
            "item": "Comfortable Cushioned Walking Shoes or Trail Sneakers",
            "why": "Prioritize comfort and decent grip on damp or uneven paths.",
        },
    }


def _time_of_day_outfits(effective_tier: str) -> list[dict[str, str]]:
    """Suggest morning, afternoon, and night outfits adjusted to cold severity."""
    if effective_tier in {"extreme", "very_cold"}:
        return [
            {
                "period": "Morning (Crisp / Frosty Start)",
                "outfit": "Heavy thermal top & bottom + fleece pullover + waterproof insulated parka/puffer + wool socks + snow boots + beanie + neck buff + lined gloves.",
                "tip": "Mornings often have the slickest ice on sidewalks and roads — take short, steady steps.",
            },
            {
                "period": "Afternoon (Brightest / Most Active)",
                "outfit": "Keep thermal base + zip fleece or light puffer (stow outer shell if sunny and calm) + UV sunglasses + waterproof boots + light liner gloves.",
                "tip": "Unzip slightly if hiking uphill so you don't sweat heavily inside your layers.",
            },
            {
                "period": "Night (Sharp Temperature Drop)",
                "outfit": "Full 3-layer stack + extra sweater/fleece if sensitive to cold + insulated mittens + ear-covering beanie + dry spare socks back at hotel.",
                "tip": "Keep your phone in an inside jacket pocket so the cold doesn't drain the battery suddenly.",
            },
        ]
    return [
        {
            "period": "Morning (Cool Viewpoints & Breeze)",
            "outfit": "Light thermal top + fleece jacket + wind-resistant outer layer + jeans/trek pants + wool-blend socks + sturdy shoes + beanie.",
            "tip": "Layering lets you shed your jacket easily once the sun warms the valley.",
        },
        {
            "period": "Afternoon (Comfortable Exploration)",
            "outfit": "Thermal or breathable long-sleeve shirt + light sweater/open fleece + comfortable walking pants + grip shoes + sunglasses.",
            "tip": "Carry your packable jacket in a small daypack in case clouds roll in suddenly.",
        },
        {
            "period": "Night (Chilly Air)",
            "outfit": "Thermal base + fleece + insulated puffer/windbreaker + light gloves + warm scarf or neck gaiter + wool socks.",
            "tip": "Change into dry, cozy sleepwear inside and drink something warm before bed.",
        },
    ]


def _activity_gear(activities: list[str], effective_tier: str) -> dict[str, list[str]]:
    """Return clothing and gear suggestions keyed by selected activity."""
    catalog: dict[str, list[str]] = {
        "Sightseeing": [
            "Layered jacket you can unzip easily when entering heated museums, temples, or cafes.",
            "Crossbody bag or compact daypack with thermos flask, lip balm, and tissues.",
            "Comfortable high-grip waterproof boots suitable for standing and slow walking.",
            "Touchscreen liner gloves so you can capture photos without freezing your fingers.",
        ],
        "Hiking": [
            "Moisture-wicking synthetic or merino base layer (avoid heavy cotton hoodies).",
            "Zippered fleece mid-layer to vent heat while climbing uphill.",
            "Quick-dry, wind-resistant trekking pants instead of stiff denim jeans.",
            "Ankle-support waterproof hiking boots, extra wool socks, and optional trekking poles.",
        ],
        "Snow Activities": [
            "Waterproof snow pants or water-resistant ski trousers (jeans soak and freeze fast).",
            "Waterproof insulated mittens/gloves + a dry backup pair.",
            "Waterproof gaiters or snug pant cuffs to stop snow from entering your boots.",
            "UV sunglasses or snow goggles to reduce bright snow glare.",
        ],
        "Photography": [
            "Thin merino/touchscreen liner gloves worn inside flip-top mittens.",
            "Spare camera batteries kept warm in an inner jacket pocket.",
            "Silica gel pack or microfiber cloth to handle condensation when moving indoors.",
            "Hand warmers for long tripod waits during sunrise, sunset, or aurora viewing.",
        ],
        "Local Markets & Cafes": [
            "Smart-casual warm coat/puffer that is easy to hang or carry inside small shops.",
            "Slip-resistant insulated boots for damp cobblestones or evening frost.",
            "Light scarf/beanie for transitions between streets and warm eateries.",
            "Small inner zippered pocket for cash, cards, and phone.",
        ],
        "Skiing / Snowboarding": [
            "Waterproof ski/snowboard jacket and bib/pants (can often be rented on site).",
            "Helmet, anti-fog snow goggles, and a breathable balaclava/neck gaiter.",
            "Over-the-calf thin-to-medium merino ski socks (no doubling up socks).",
            "Waterproof ski gloves/mittens with wrist leashes.",
        ],
    }
    if not activities:
        return {"General Winter Travel": catalog["Sightseeing"]}
    return {act: catalog[act] for act in activities if act in catalog}


def _build_packing_checklist(
    trip_days: int,
    cold_tolerance: str,
    effective_tier: str,
    activities: list[str],
) -> list[dict[str, Any]]:
    """Build duration-scaled packing checklist items grouped by category."""
    days = max(1, min(60, int(trip_days)))
    # Smart laundry-aware counts so multi-week trips don't suggest absurd luggage
    thermal_sets = min(5, max(2, math.ceil(days / 2)))
    if cold_tolerance == "Low" and effective_tier in {"very_cold", "extreme"}:
        thermal_sets = min(6, thermal_sets + 1)
    wool_socks = min(7, max(2, days if days <= 5 else math.ceil(days * 0.75)))
    undergarments = min(10, max(3, days + 1))
    outer_pants = min(4, max(2, math.ceil(days / 3)))
    mid_layers = 2 if days <= 4 else 3
    if effective_tier in {"very_cold", "extreme"}:
        mid_layers = max(mid_layers, 2)

    items: list[dict[str, Any]] = [
        # Base & Thermal
        {"category": "Thermal & Base Layers", "item": "Thermal top & bottom sets (merino or synthetic)", "qty": f"{thermal_sets} sets", "priority": "Essential"},
        {"category": "Thermal & Base Layers", "item": "Breathable undergarments", "qty": f"{undergarments}", "priority": "Essential"},
        {"category": "Thermal & Base Layers", "item": "Comfortable thermal/fleece sleepwear", "qty": "1–2 sets", "priority": "Essential"},
        # Mid & Outer Clothing
        {"category": "Mid & Outer Layers", "item": "Fleece pullover / wool sweater", "qty": f"{mid_layers}", "priority": "Essential"},
        {"category": "Mid & Outer Layers", "item": "Windproof insulated outer jacket / parka", "qty": "1", "priority": "Essential"},
        {"category": "Mid & Outer Layers", "item": "Warm fleece-lined or trekking pants", "qty": f"{outer_pants}", "priority": "Essential"},
        # Extremity Protection
        {"category": "Hands, Feet, Face & Ears", "item": "Wool / merino winter socks", "qty": f"{wool_socks} pairs", "priority": "Essential"},
        {"category": "Hands, Feet, Face & Ears", "item": "Insulated waterproof gloves or mittens", "qty": "1 pair (+1 spare if snow)", "priority": "Essential"},
        {"category": "Hands, Feet, Face & Ears", "item": "Thin touchscreen liner gloves", "qty": "1 pair", "priority": "Recommended"},
        {"category": "Hands, Feet, Face & Ears", "item": "Ear-covering beanie / knit cap", "qty": "1–2", "priority": "Essential"},
        {"category": "Hands, Feet, Face & Ears", "item": "Neck gaiter / fleece buff or warm scarf", "qty": "1–2", "priority": "Essential"},
        # Footwear
        {"category": "Footwear", "item": "Waterproof high-grip winter / snow boots", "qty": "1 pair", "priority": "Essential"},
        {"category": "Footwear", "item": "Warm indoor slippers / hotel socks", "qty": "1 pair", "priority": "Recommended"},
        # Essentials & Care
        {"category": "Winter Essentials & Care", "item": "SPF lip balm & rich barrier moisturizer", "qty": "1 each", "priority": "Essential"},
        {"category": "Winter Essentials & Care", "item": "Broad-spectrum sunscreen (UV reflects off snow)", "qty": "1 tube", "priority": "Essential"},
        {"category": "Winter Essentials & Care", "item": "UV sunglasses (or snow goggles)", "qty": "1 pair", "priority": "Essential"},
        {"category": "Winter Essentials & Care", "item": "Insulated thermos flask (warm water / tea)", "qty": "1", "priority": "Recommended"},
        {"category": "Winter Essentials & Care", "item": "Power bank (keep in inner warm pocket)", "qty": "1", "priority": "Essential"},
        {"category": "Winter Essentials & Care", "item": "Compact daypack + zip-lock bags for damp socks/gear", "qty": "1 set", "priority": "Recommended"},
        {"category": "Winter Essentials & Care", "item": "Personal medications & basic first-aid bandages", "qty": "Trip supply", "priority": "Essential"},
        {"category": "Winter Essentials & Care", "item": "Pocket tissues & hand sanitizer", "qty": "2 packs", "priority": "Essential"},
    ]

    if effective_tier in {"very_cold", "extreme"} or "Snow Activities" in activities:
        items.extend([
            {"category": "Cold & Snow Extras", "item": "Waterproof snow / ski pants", "qty": "1 pair", "priority": "Essential" if "Snow Activities" in activities else "Recommended"},
            {"category": "Cold & Snow Extras", "item": "Air-activated hand & toe warmers", "qty": f"{min(10, max(2, days))} packs", "priority": "Recommended"},
            {"category": "Cold & Snow Extras", "item": "Clip-on ice traction cleats (for slick paths)", "qty": "1 pair", "priority": "Recommended"},
        ])

    if "Hiking" in activities:
        items.extend([
            {"category": "Activity Gear", "item": "Quick-dry trekking pants (avoid denim)", "qty": "1–2 pairs", "priority": "Essential"},
            {"category": "Activity Gear", "item": "Collapsible trekking poles", "qty": "1 pair", "priority": "Optional"},
        ])

    if "Skiing / Snowboarding" in activities:
        items.extend([
            {"category": "Activity Gear", "item": "Anti-fog snow goggles & balaclava", "qty": "1 set", "priority": "Essential"},
            {"category": "Activity Gear", "item": "Helmet (often available to rent locally)", "qty": "1", "priority": "Essential"},
        ])

    if "Photography" in activities:
        items.append(
            {"category": "Activity Gear", "item": "Spare camera battery & microfiber cloth", "qty": "1 set", "priority": "Recommended"}
        )

    items.extend([
        {"category": "Documents & Safety", "item": "Offline maps downloaded + emergency contact list", "qty": "On phone + paper", "priority": "Essential"},
        {"category": "Documents & Safety", "item": "Travel ID, tickets & bookings (keep digital + copy)", "qty": "1 set", "priority": "Essential"},
    ])
    return items


def _build_shopping_checklist(effective_tier: str, activities: list[str]) -> list[dict[str, str]]:
    """Essential winter shopping checklist for first-time travellers."""
    shopping = [
        {"item": "Thermal Base Layers (Merino or Synthetic)", "what_to_look_for": "Avoid 100% cotton; check gsm weight (200+ for snow)."},
        {"item": "Waterproof Insulated Outer Jacket", "what_to_look_for": "Sealed seams, adjustable hood, room to layer fleece underneath."},
        {"item": "Wool / Merino Winter Socks", "what_to_look_for": "Cushioned sole, moisture-wicking, comfortable calf height."},
        {"item": "High-Grip Waterproof Boots", "what_to_look_for": "Deep rubber lugs; break them in 3–5 days before travel."},
        {"item": "Touchscreen Liner + Waterproof Gloves/Mittens", "what_to_look_for": "Mittens are warmer for extreme cold; liners protect fingers for photos."},
        {"item": "Lip Balm (SPF), Thick Moisturizer & Sunscreen", "what_to_look_for": "Fragrance-free barrier cream prevents windburn and cracking."},
    ]
    if effective_tier in {"very_cold", "extreme"} or "Snow Activities" in activities:
        shopping.append({"item": "Waterproof Snow Pants / Gaiters", "what_to_look_for": "Keeps ankles and thighs dry when sitting or walking in snow."})
        shopping.append({"item": "Polarized UV Sunglasses / Goggles", "what_to_look_for": "UV400 protection to reduce snow blindness glare."})
    return shopping


def _build_daily_prep(trip_days: int, effective_tier: str, activities: list[str]) -> list[dict[str, str]]:
    """Generate practical day-by-day winter preparation suggestions."""
    days = min(trip_days, 7)  # Show first 7 structured days cleanly
    suggestions = [
        ("Day 1 — Arrival & Acclimatization", "Dress warmly before stepping outside the airport/station. Check local ground conditions, drink warm water, avoid strenuous walks right away, and confirm tomorrow's weather."),
        ("Day 2 — Gentle Sightseeing & Gear Test", "Test your layering combo on shorter outdoor stretches first. Notice whether your hands, ears, or toes cool down fast and adjust socks/gloves accordingly."),
        ("Day 3 — Peak Activity Day", "Pack dry spare socks, liner gloves, thermos, and snacks. Start after sunrise warms the air slightly and head back before dark if roads get icy."),
        ("Day 4 — Local Culture, Markets & Recovery", "Balance cold excursions with warm indoor breaks (museums, cafes, local soups). Air out thermals and dry boots away from direct heat."),
        ("Day 5 — Scenic Exploration / Snow Fun", "If visiting snow or high passes, wear waterproof pants and UV sunglasses. Use short, careful steps on packed snow and check return transport timings early."),
        ("Day 6 — Buffer & Souvenir Day", "Keep flexibility for weather delays (common in winter mountains). Re-apply moisturizer and keep phone batteries charged inside your jacket."),
        ("Day 7 — Pack-Up & Departure", "Keep a warm outer jacket, beanie, and dry socks accessible until departure. Check you haven't left drying gloves or chargers in the room."),
    ]
    if "Skiing / Snowboarding" in activities and len(suggestions) >= 3:
        suggestions[2] = (
            "Day 3 — Ski / Snow Slope Day",
            "Use ski goggles, helmet, and thin-to-medium merino socks. Take regular hydration breaks — cold air hides thirst and exertion drains energy fast.",
        )
    if effective_tier == "extreme":
        suggestions[0] = (
            suggestions[0][0],
            suggestions[0][1] + " In extreme cold, limit bare skin exposure outdoors and watch for early numbness in fingers, toes, or ears.",
        )
    return [{"day": title, "plan": plan} for title, plan in suggestions[:days]]


def get_safety_tips(effective_tier: str | None = None) -> dict[str, list[str]]:
    """Return structured cold-weather safety and emergency guidance.

    Educational guidance only — not medical diagnosis or treatment.
    """
    general = [
        "Stay dry first: moisture conducts heat away from your body far faster than dry cold air.",
        "Layer up before you feel cold — it is much easier to retain warmth than to warm back up from shivering.",
        "Drink warm water or herbal tea regularly even if you do not feel thirsty in chilly weather.",
        "Walk with short, flat-footed steps ('penguin walk') on icy steps, bridges, and packed snow.",
        "Keep phones, camera batteries, and power banks in inner jacket pockets close to body heat.",
        "Share your daily route and return time with a travel companion or hotel front desk.",
        "Check local weather and road advisories before traveling to high-altitude passes.",
    ]
    if effective_tier in {"very_cold", "extreme"}:
        general.insert(
            0,
            "Wind chill sharply lowers perceived temperature — prioritize a windproof outer shell, face buff, and ear protection.",
        )

    emergency = [
        "If someone develops uncontrollable shivering, slurred speech, confusion, extreme drowsiness, or clumsy movements, move them to a warm, dry shelter immediately and seek emergency medical help.",
        "If skin (fingers, toes, nose, ears) looks unusually pale, waxy, hard, or feels numb, gently move to warmth and avoid rubbing the skin vigorously or applying very hot water.",
        "Remove any wet clothing carefully and cover with dry blankets or warm dry layers while awaiting professional medical care.",
        "Never rely on alcohol to 'warm up' — it increases heat loss and impairs cold-weather judgment.",
        "Save local emergency numbers offline before heading into mountain or remote winter areas.",
        "Note: Raha-AI provides general preparedness tips only and is not a medical service or substitute for qualified emergency care.",
    ]

    first_time_tips = [
        "Break in new winter boots at home for a few days so you don't get painful blisters on day one.",
        "Over-tight socks and shoes trap less warm air — leave a tiny bit of wiggle room for your toes.",
        "Carry cash and dry energy snacks (nuts, dates, dark chocolate) on mountain excursions.",
        "Ask your hotel or driver about road snow chains and daylight return cutoffs before heading up passes.",
        "Step into heated indoor areas for 10–15 minutes every hour or two on very cold sightseeing days.",
    ]
    return {
        "daily_safety": general,
        "emergency_guidance": emergency,
        "first_time_snow": first_time_tips,
    }


def generate_winter_plan(
    destination: str,
    month: str,
    trip_days: int,
    cold_tolerance: str,
    activities: list[str],
    weather_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate a complete personalized winter preparation plan."""
    clean_dest = (destination or "Your destination").strip()
    base_tier, profile = _base_severity_for_trip(clean_dest, month)
    effective_tier = _adjust_severity_for_tolerance(base_tier, cold_tolerance)

    safety = get_safety_tips(effective_tier)
    checklist = _build_packing_checklist(trip_days, cold_tolerance, effective_tier, activities)

    return {
        "destination": clean_dest,
        "matched_profile_name": profile.name if profile else None,
        "matched_region": profile.region if profile else None,
        "month": month,
        "trip_days": int(trip_days),
        "cold_tolerance": cold_tolerance,
        "activities": list(activities),
        "base_severity": base_tier,
        "effective_severity": effective_tier,
        "severity_label": SEVERITY_LABELS[effective_tier],
        "base_severity_label": SEVERITY_LABELS[base_tier],
        "seasonal_note": (
            profile.typical_conditions_note
            if profile
            else (
                f"General seasonal guidance for {month} (no curated local climate profile found for '{clean_dest}'). "
                "Please verify official local forecasts closer to your departure date."
            )
        ),
        "altitude_note": profile.altitude_note if profile else "",
        "local_tip": profile.local_tip if profile else "Layering flexibly lets you adapt easily when exact local conditions shift.",
        "data_source_label": "General Seasonal Guidance (NOT live weather forecast)",
        "weather_info": weather_info or {"available": False, "source": "none", "message": "Live weather not queried."},
        "core_clothing": _core_clothing_recommendations(effective_tier),
        "three_layer_guide": get_three_layer_guide(),
        "thermal_tips": get_thermal_usage_tips(),
        "extremity_protection": get_extremity_protection_guide(effective_tier),
        "outfits_by_time": _time_of_day_outfits(effective_tier),
        "activity_gear": _activity_gear(activities, effective_tier),
        "packing_checklist": checklist,
        "shopping_checklist": _build_shopping_checklist(effective_tier, activities),
        "daily_prep": _build_daily_prep(int(trip_days), effective_tier, activities),
        "safety_tips": safety,
    }


def format_checklist_markdown(plan: dict[str, Any], checked_keys: set[str] | None = None) -> str:
    """Export packing checklist as readable Markdown."""
    checked = checked_keys or set()
    lines = [
        f"# Raha-AI Winter Packing Checklist — {plan['destination']}",
        "",
        f"- **Travel Month:** {plan['month']}",
        f"- **Trip Duration:** {plan['trip_days']} days",
        f"- **Cold Tolerance:** {plan['cold_tolerance']}",
        f"- **Preparation Tier:** {plan['severity_label']}",
        f"- **Activities:** {', '.join(plan['activities']) if plan['activities'] else 'General sightseeing'}",
        f"- **Note:** {plan['data_source_label']}",
        "",
    ]
    current_cat = None
    for idx, entry in enumerate(plan["packing_checklist"]):
        if entry["category"] != current_cat:
            current_cat = entry["category"]
            lines.append(f"## {current_cat}")
        key = f"{entry['category']}::{entry['item']}::{idx}"
        mark = "x" if key in checked else " "
        lines.append(f"- [{mark}] **{entry['item']}** — {entry['qty']} *({entry['priority']})*")
    lines.append("")
    lines.append("---")
    lines.append("Generated by Raha-AI — Your Intelligent Winter Travel Companion.")
    return "\n".join(lines)


def format_checklist_csv(plan: dict[str, Any], checked_keys: set[str] | None = None) -> str:
    """Export packing checklist as UTF-8 CSV."""
    checked = checked_keys or set()
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Packed", "Category", "Item", "Quantity", "Priority"])
    for idx, entry in enumerate(plan["packing_checklist"]):
        key = f"{entry['category']}::{entry['item']}::{idx}"
        writer.writerow([
            "Yes" if key in checked else "No",
            entry["category"],
            entry["item"],
            entry["qty"],
            entry["priority"],
        ])
    return buffer.getvalue()
