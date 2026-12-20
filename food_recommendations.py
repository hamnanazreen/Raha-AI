"""Food Near Me module for Raha-AI.

Honesty & Privacy Rules:
- NEVER invent restaurant names, ratings, addresses, prices, or opening hours.
- External restaurant lookups run ONLY when:
  1. The user explicitly grants area/location lookup consent, AND
  2. Live places lookups are enabled in configuration.
- Supported verified sources:
  1. Geoapify Places API (when `GEOAPIFY_API_KEY` is configured).
  2. Public OpenStreetMap Nominatim + Overpass API (real mapped restaurants/cafes,
     no fabricated ratings/prices/hours).
- When no external API is connected or reachable, returns curated **general warm
  winter food suggestions** clearly distinguished from live restaurant listings.
"""

from __future__ import annotations

from typing import Any

import requests

from config import REQUEST_TIMEOUT_SECONDS, get_config, get_secret_env
from privacy import sanitize_error_message


DIETARY_OPTIONS = ["All", "Vegetarian", "Non-Vegetarian", "Vegan"]


# General warm meal, soup & beverage ideas (NOT specific restaurant listings).
GENERAL_WINTER_FOODS: list[dict[str, Any]] = [
    {
        "name": "Ginger-Garlic Vegetable Soup",
        "category": "Hot Soup",
        "dietary": "Vegetarian",
        "vegan": True,
        "why_good_in_winter": "Hydrating, light on the stomach, and naturally warming after chilly sightseeing.",
        "keywords": ("soup", "warm", "veg", "ginger", "light"),
    },
    {
        "name": "Hearty Lentil Soup / Dal Tadka with Rice or Roti",
        "category": "Warm Meal",
        "dietary": "Vegetarian",
        "vegan": True,
        "why_good_in_winter": "Rich in protein and steady carbohydrates to help maintain energy in cold weather.",
        "keywords": ("dal", "lentil", "meal", "dinner", "lunch", "protein", "indian"),
    },
    {
        "name": "Thukpa (Himalayan Noodle Soup)",
        "category": "Hot Soup / Meal",
        "dietary": "Vegetarian",
        "vegan": True,
        "why_good_in_winter": "Classic mountain comfort bowl available in both vegetarian and chicken/egg styles across Himalayan destinations.",
        "keywords": ("noodle", "soup", "mountain", "kashmir", "manali", "shimla", "leh", "sikkim", "darjeeling", "tibet"),
    },
    {
        "name": "Steamed Vegetable Momos with Hot Broth",
        "category": "Warm Snack / Meal",
        "dietary": "Vegetarian",
        "vegan": True,
        "why_good_in_winter": "Easy warm stop between outdoor walks; pair with clear soup instead of overly spicy chutney if sensitive.",
        "keywords": ("momo", "dumpling", "snack", "mountain", "manali", "shimla", "sikkim", "darjeeling", "leh"),
    },
    {
        "name": "Kashmiri Kahwa (Spiced Green Tea with Saffron & Almonds)",
        "category": "Warm Beverage",
        "dietary": "Vegetarian",
        "vegan": True,
        "why_good_in_winter": "Traditional warming drink with cardamom, cinnamon, and crushed almonds; ideal for cold mornings.",
        "keywords": ("tea", "kahwa", "drink", "beverage", "kashmir", "gulmarg", "srinagar", "warm"),
    },
    {
        "name": "Masala Chai / Ginger-Honey Herbal Tea",
        "category": "Warm Beverage",
        "dietary": "Vegetarian",
        "vegan": False,
        "why_good_in_winter": "Quick warm-up break during sightseeing. Ask for plain ginger-lemon-honey tea for a dairy-free option.",
        "keywords": ("chai", "tea", "ginger", "drink", "beverage", "morning"),
    },
    {
        "name": "Creamy Tomato Soup with Toasted Bread",
        "category": "Hot Soup",
        "dietary": "Vegetarian",
        "vegan": False,
        "why_good_in_winter": "Widely available in cafes worldwide; gentle, comforting, and easy to find for first-time travelers.",
        "keywords": ("tomato", "soup", "bread", "cafe", "lunch", "europe", "swiss", "iceland"),
    },
    {
        "name": "Warm Oats / Porridge with Nuts & Dates",
        "category": "Breakfast",
        "dietary": "Vegetarian",
        "vegan": True,
        "why_good_in_winter": "Slow-releasing energy for crisp morning departures and hiking days.",
        "keywords": ("breakfast", "oats", "porridge", "nuts", "hike", "energy"),
    },
    {
        "name": "Khichdi (Comfort Rice & Lentil One-Pot Meal)",
        "category": "Warm Meal",
        "dietary": "Vegetarian",
        "vegan": True,
        "why_good_in_winter": "Warm, simple, and easy to digest when adjusting to cold climates or high altitude.",
        "keywords": ("khichdi", "rice", "dinner", "altitude", "light", "indian"),
    },
    {
        "name": "Hot Chocolate / Spiced Oat Cocoa",
        "category": "Warm Beverage",
        "dietary": "Vegetarian",
        "vegan": False,
        "why_good_in_winter": "Morale booster and quick calorie source during snowy outdoor explorations.",
        "keywords": ("chocolate", "cocoa", "cafe", "drink", "sweet", "snow"),
    },
    {
        "name": "Chicken Clear Soup / Sweet Corn Chicken Soup",
        "category": "Hot Soup",
        "dietary": "Non-Vegetarian",
        "vegan": False,
        "why_good_in_winter": "Warm protein-rich broth that hydrates well and helps you recover after walking in cold wind.",
        "keywords": ("chicken", "soup", "broth", "warm", "protein", "dinner"),
    },
    {
        "name": "Chicken or Mutton Thukpa / Ramen Bowl",
        "category": "Warm Meal",
        "dietary": "Non-Vegetarian",
        "vegan": False,
        "why_good_in_winter": "Hot savory broth, tender noodles, and protein make this a winter favorite from the Himalayas to Hokkaido.",
        "keywords": ("ramen", "thukpa", "noodle", "chicken", "mutton", "sapporo", "japan", "meal"),
    },
    {
        "name": "Slow-Cooked Chicken Stew or Kashmiri Yakhni",
        "category": "Warm Meal",
        "dietary": "Non-Vegetarian",
        "vegan": False,
        "why_good_in_winter": "Comforting warm dinner rich in aromatic spices and sustaining warmth.",
        "keywords": ("stew", "yakhni", "kashmir", "dinner", "curry", "chicken", "mutton"),
    },
    {
        "name": "Hot Egg Scramble / Boiled Eggs with Toast",
        "category": "Breakfast",
        "dietary": "Non-Vegetarian",
        "vegan": False,
        "why_good_in_winter": "High-protein warm breakfast to fuel outdoor snow activities and long sightseeing walks.",
        "keywords": ("egg", "breakfast", "toast", "protein", "morning"),
    },
    {
        "name": "Hearty Lamb / Beef Soup (Alpine or Nordic Style)",
        "category": "Hot Soup / Meal",
        "dietary": "Non-Vegetarian",
        "vegan": False,
        "why_good_in_winter": "Classic cold-climate stew in destinations like Iceland, Norway, Canada, and the Alps.",
        "keywords": ("lamb", "beef", "stew", "soup", "iceland", "reykjavik", "norway", "tromso", "banff", "zurich"),
    },
]


def get_general_food_suggestions(
    destination: str = "",
    dietary: str = "All",
    search_query: str = "",
) -> list[dict[str, Any]]:
    """Filter curated general winter food ideas honestly by preference & keyword."""
    query = (search_query or "").strip().lower()
    dest = (destination or "").strip().lower()

    results: list[tuple[int, dict[str, Any]]] = []
    for item in GENERAL_WINTER_FOODS:
        if dietary == "Vegetarian" and item["dietary"] != "Vegetarian":
            continue
        if dietary == "Non-Vegetarian" and item["dietary"] != "Non-Vegetarian":
            continue
        if dietary == "Vegan" and not item["vegan"]:
            continue

        searchable = f"{item['name']} {item['category']} {item['why_good_in_winter']} {' '.join(item['keywords'])}".lower()
        if query and query not in searchable:
            continue

        # Light relevance boost if destination matches regional keyword
        score = sum(1 for kw in item["keywords"] if dest and kw in dest)
        results.append((score, item))

    results.sort(key=lambda pair: (-pair[0], pair[1]["category"], pair[1]["name"]))
    return [pair[1] for pair in results]


def _dietary_matches_place(cuisine: str, dietary: str, name: str = "") -> bool:
    """Apply best-effort dietary filter only when API cuisine tags support it."""
    if dietary == "All":
        return True
    blob = f"{cuisine} {name}".lower()
    if dietary == "Vegetarian":
        return any(k in blob for k in ("vegetarian", "vegan", "pure veg", "veg", "salad", "indian", "cafe", "bakery", "tea"))
    if dietary == "Vegan":
        return any(k in blob for k in ("vegan", "plant", "juice", "tea"))
    if dietary == "Non-Vegetarian":
        return not any(k in blob for k in ("pure veg", "strictly vegetarian", "vegan only"))
    return True


def _query_geoapify_places(area_query: str, search_query: str, dietary: str) -> dict[str, Any]:
    """Fetch verified restaurants/cafes using Geoapify API (requires GEOAPIFY_API_KEY)."""
    api_key = get_secret_env("GEOAPIFY_API_KEY")
    if not api_key:
        return {"available": False, "source": "geoapify", "places": [], "message": "GEOAPIFY_API_KEY not configured."}

    try:
        # Step 1: Geocode the entered area/city (never tracks GPS automatically)
        geo_resp = requests.get(
            "https://api.geoapify.com/v1/geocode/search",
            params={"text": area_query, "limit": 1, "apiKey": api_key},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        geo_resp.raise_for_status()
        features = geo_resp.json().get("features") or []
        if not features:
            return {
                "available": False,
                "source": "Geoapify Places API",
                "places": [],
                "message": f"Could not find coordinates for '{area_query}'. Try a broader city or area name.",
            }
        props = features[0].get("properties", {})
        lon = props.get("lon")
        lat = props.get("lat")
        resolved_name = props.get("formatted") or area_query

        # Step 2: Search verified catering places within 3 km
        place_params: dict[str, Any] = {
            "categories": "catering.restaurant,catering.cafe",
            "filter": f"circle:{lon},{lat},3000",
            "limit": 15,
            "apiKey": api_key,
        }
        if search_query.strip():
            place_params["name"] = search_query.strip()

        places_resp = requests.get(
            "https://api.geoapify.com/v2/places",
            params=place_params,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        places_resp.raise_for_status()
        raw_features = places_resp.json().get("features") or []

        places: list[dict[str, str]] = []
        for feat in raw_features:
            p = feat.get("properties", {})
            name = (p.get("name") or "").strip()
            if not name:
                continue
            cuisine = ", ".join(p.get("catering", {}).get("cuisine", [])) if isinstance(p.get("catering"), dict) else ""
            if not _dietary_matches_place(cuisine, dietary, name):
                continue
            website = (p.get("website") or "").strip()
            if website and not website.startswith(("http://", "https://")):
                website = ""
            places.append({
                "name": name,
                "address": (p.get("formatted") or p.get("address_line2") or "Address not listed in source").strip(),
                "cuisine": cuisine.replace("_", " ").title() if cuisine else "Not specified by source",
                "website": website,
                "source_label": "Geoapify Places API",
                "map_url": (
                    f"https://www.openstreetmap.org/?mlat={p.get('lat')}&mlon={p.get('lon')}#map=16/{p.get('lat')}/{p.get('lon')}"
                    if p.get("lat") is not None and p.get("lon") is not None
                    else ""
                ),
            })

        return {
            "available": True,
            "source": "Geoapify Places API",
            "resolved_area": resolved_name,
            "places": places,
            "message": (
                f"Showing {len(places)} verified place(s) near {resolved_name}."
                if places
                else f"No matching restaurants found via Geoapify near '{resolved_name}' with the current filter."
            ),
        }
    except requests.RequestException as exc:
        return {
            "available": False,
            "source": "Geoapify Places API",
            "places": [],
            "message": sanitize_error_message(f"Geoapify lookup failed: {exc}"),
        }


def _query_openstreetmap_places(area_query: str, search_query: str, dietary: str) -> dict[str, Any]:
    """Fetch real mapped restaurants/cafes via public OpenStreetMap Nominatim + Overpass.

    Never fabricates ratings, prices, or opening hours if missing in OSM data.
    """
    headers = {"User-Agent": "RahaAI-WinterTravelCompanion/1.0 (hackathon-project)"}
    try:
        geo_resp = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": area_query, "format": "json", "limit": 1},
            headers=headers,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        geo_resp.raise_for_status()
        results = geo_resp.json() or []
        if not results:
            return {
                "available": False,
                "source": "OpenStreetMap",
                "places": [],
                "message": f"No map location found for '{area_query}'. Try adding the city or country.",
            }

        lat = float(results[0]["lat"])
        lon = float(results[0]["lon"])
        resolved_name = results[0].get("display_name", area_query)

        overpass_query = (
            f'[out:json][timeout:8];'
            f'('
            f'node["amenity"~"restaurant|cafe"](around:2500,{lat},{lon});'
            f'way["amenity"~"restaurant|cafe"](around:2500,{lat},{lon});'
            f');'
            f'out center tags 20;'
        )
        ov_resp = requests.post(
            "https://overpass-api.de/api/interpreter",
            data={"data": overpass_query},
            headers=headers,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        ov_resp.raise_for_status()
        elements = ov_resp.json().get("elements") or []

        kw = (search_query or "").strip().lower()
        places: list[dict[str, str]] = []
        seen_names: set[str] = set()
        for el in elements:
            tags = el.get("tags") or {}
            name = (tags.get("name") or "").strip()
            if not name or name.lower() in seen_names:
                continue
            cuisine = (tags.get("cuisine") or "").replace(";", ", ").replace("_", " ").strip()
            diet_tags = " ".join(
                k for k in ("diet:vegetarian", "diet:vegan") if tags.get(k) == "yes"
            )
            if kw and kw not in f"{name} {cuisine}".lower():
                continue
            if dietary == "Vegetarian" and "vegetarian" not in diet_tags and "vegan" not in diet_tags:
                if not _dietary_matches_place(cuisine, dietary, name):
                    continue
            if dietary == "Vegan" and "vegan" not in diet_tags and not _dietary_matches_place(cuisine, dietary, name):
                continue
            if dietary == "Non-Vegetarian" and not _dietary_matches_place(cuisine, dietary, name):
                continue

            street = tags.get("addr:street", "")
            city = tags.get("addr:city", "")
            housenumber = tags.get("addr:housenumber", "")
            addr_parts = [p for p in [f"{housenumber} {street}".strip(), city] if p]
            address = ", ".join(addr_parts) if addr_parts else "Area listed in OpenStreetMap (street address not mapped)"

            website = (tags.get("website") or tags.get("contact:website") or "").strip()
            if website and not website.startswith(("http://", "https://")):
                website = ""

            el_lat = el.get("lat") or (el.get("center") or {}).get("lat")
            el_lon = el.get("lon") or (el.get("center") or {}).get("lon")
            map_url = (
                f"https://www.openstreetmap.org/?mlat={el_lat}&mlon={el_lon}#map=16/{el_lat}/{el_lon}"
                if el_lat is not None and el_lon is not None
                else ""
            )
            seen_names.add(name.lower())
            places.append({
                "name": name,
                "address": address,
                "cuisine": cuisine.title() if cuisine else "Not specified by source",
                "website": website,
                "source_label": "OpenStreetMap (Overpass API)",
                "map_url": map_url,
            })

        return {
            "available": True,
            "source": "OpenStreetMap (Nominatim + Overpass API)",
            "resolved_area": resolved_name,
            "places": places[:12],
            "message": (
                f"Showing {min(12, len(places))} verified OpenStreetMap place(s) near {resolved_name}."
                if places
                else f"No matching restaurants mapped on OpenStreetMap near '{area_query}' for this filter."
            ),
        }
    except (requests.RequestException, ValueError):
        return {
            "available": False,
            "source": "OpenStreetMap",
            "places": [],
            "message": "External restaurant lookup API is currently unreachable (offline or rate-limited). Showing honest general food suggestions instead.",
        }


def search_nearby_restaurants(
    area_query: str,
    consent_granted: bool,
    dietary: str = "All",
    search_query: str = "",
) -> dict[str, Any]:
    """Search verified restaurants when explicitly consented & reachable.

    Never fabricates results; falls back cleanly to a clear status message so
    the UI displays general warm winter food suggestions instead.
    """
    cfg = get_config()
    clean_area = (area_query or "").strip()

    if not consent_granted:
        return {
            "available": False,
            "source": "consent_required",
            "places": [],
            "message": "Location-area lookup is turned off. Enable optional consent below if you want Raha-AI to query a verified places API for this area.",
        }
    if not clean_area:
        return {
            "available": False,
            "source": "validation",
            "places": [],
            "message": "Please enter a destination or neighborhood name to search.",
        }
    if not cfg.enable_live_places:
        return {
            "available": False,
            "source": "disabled",
            "places": [],
            "message": "Live restaurant lookups are disabled in configuration. Showing general winter food suggestions instead.",
        }

    # Prefer Geoapify when API key is configured
    if cfg.geoapify_configured:
        result = _query_geoapify_places(clean_area, search_query, dietary)
        if result["available"]:
            return result
        return result

    # Otherwise try OpenStreetMap public data (honest, no fake ratings/prices)
    return _query_openstreetmap_places(clean_area, search_query, dietary)
