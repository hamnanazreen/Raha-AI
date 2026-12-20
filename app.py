"""Raha-AI — Your Intelligent Winter Travel Companion.

AWS Winter Hackathon Project built with Python, Streamlit, and optional
Amazon Bedrock / AWS S3 / AWS Lambda integration.
"""

from __future__ import annotations

import html
from typing import Any

import pandas as pd
import streamlit as st

from aws_integration import (
    get_aws_architecture_summary,
    upload_checklist_to_s3,
    verify_aws_identity,
)
from chatbot import ask_raha, get_suggested_questions
from config import (
    APP_NAME,
    APP_SUBTITLE,
    APP_TAGLINE,
    APP_VERSION,
    AVAILABLE_ACTIVITIES,
    COLD_TOLERANCE_LEVELS,
    MONTHS,
    get_config,
)
from food_recommendations import (
    DIETARY_OPTIONS,
    get_general_food_suggestions,
    search_nearby_restaurants,
)
from privacy import (
    DATA_INVENTORY,
    PRIVACY_POLICY_SECTIONS,
    clear_chat_history,
    clear_food_search_data,
    clear_session_data,
    delete_saved_preferences,
    ensure_privacy_consents,
    validate_destination_input,
    validate_trip_duration,
)
from recommendations import (
    fetch_verified_weather,
    format_checklist_csv,
    format_checklist_markdown,
    generate_winter_plan,
    get_extremity_protection_guide,
    get_safety_tips,
    get_thermal_usage_tips,
    get_three_layer_guide,
)


NAV_SECTIONS = [
    "🏠 Home Dashboard",
    "🧳 My Winter Preparation",
    "🧥 Clothing and Layering Guide",
    "✅ Winter Packing Checklist",
    "💬 Ask Raha – AI Chatbot",
    "🍲 Food Near Me",
    "🛡️ Winter Safety Guide",
    "🔒 Privacy and Security",
    "ℹ️ About Raha-AI",
]


def _esc(value: Any) -> str:
    """HTML-escape any dynamic or user-provided text before inserting into HTML."""
    return html.escape(str(value if value is not None else ""))


def inject_winter_theme() -> None:
    """Apply a crisp, premium winter-blue, white, and icy Streamlit theme."""
    st.markdown(
        """
        <style>
            :root {
                --raha-deep: #0b3b66;
                --raha-blue: #1665a3;
                --raha-sky: #e8f4fc;
                --raha-ice: #f4f9fd;
                --raha-border: #cde3f5;
                --raha-text: #0f172a;
                --raha-muted: #475569;
            }
            .stApp {
                background: linear-gradient(180deg, #f4f9fd 0%, #ffffff 42%, #eef6fc 100%);
                color: var(--raha-text);
            }
            section[data-testid="stSidebar"] {
                background: linear-gradient(180deg, #0b3b66 0%, #124e82 58%, #1665a3 100%);
                color: #f8fafc;
            }
            section[data-testid="stSidebar"] .stMarkdown,
            section[data-testid="stSidebar"] label,
            section[data-testid="stSidebar"] p,
            section[data-testid="stSidebar"] h1,
            section[data-testid="stSidebar"] h2,
            section[data-testid="stSidebar"] h3,
            section[data-testid="stSidebar"] span {
                color: #f8fafc !important;
            }
            section[data-testid="stSidebar"] div[role="radiogroup"] label {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 10px;
                padding: 0.45rem 0.7rem;
                margin-bottom: 0.3rem;
                transition: background 0.15s ease;
            }
            section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
                background: rgba(255, 255, 255, 0.18);
            }
            .raha-hero {
                background: linear-gradient(125deg, #0b3b66 0%, #1665a3 55%, #3b95d6 100%);
                color: #ffffff;
                padding: 1.8rem 2rem;
                border-radius: 20px;
                box-shadow: 0 12px 30px rgba(11, 59, 102, 0.16);
                margin-bottom: 1.25rem;
            }
            .raha-hero h1 {
                margin: 0 0 0.35rem 0;
                font-size: 2.05rem;
                font-weight: 800;
                letter-spacing: -0.02em;
                color: #ffffff;
            }
            .raha-hero p {
                margin: 0;
                font-size: 1.02rem;
                color: #e2f1fc;
            }
            .raha-card {
                background: #ffffff;
                border: 1px solid var(--raha-border);
                border-radius: 16px;
                padding: 1.15rem 1.25rem;
                box-shadow: 0 6px 18px rgba(15, 76, 129, 0.06);
                margin-bottom: 0.9rem;
                height: 100%;
            }
            .raha-card h3, .raha-card h4 {
                color: var(--raha-deep);
                margin-top: 0;
                margin-bottom: 0.4rem;
            }
            .raha-card p {
                color: var(--raha-muted);
                font-size: 0.94rem;
                margin-bottom: 0.35rem;
            }
            .raha-badge {
                display: inline-block;
                padding: 0.22rem 0.65rem;
                border-radius: 999px;
                font-size: 0.78rem;
                font-weight: 600;
                margin-right: 0.35rem;
                margin-bottom: 0.35rem;
            }
            .badge-ice {
                background: #e6f4fc;
                color: #0b4a7b;
                border: 1px solid #b8dcf5;
            }
            .badge-green {
                background: #e6f7ef;
                color: #0f5f3c;
                border: 1px solid #b2e2ca;
            }
            .badge-amber {
                background: #fff6e5;
                color: #8a4b00;
                border: 1px solid #f6d59a;
            }
            .raha-stat {
                background: #ffffff;
                border: 1px solid var(--raha-border);
                border-radius: 14px;
                padding: 0.95rem 1.1rem;
                text-align: center;
                box-shadow: 0 4px 12px rgba(15, 76, 129, 0.05);
            }
            .raha-stat .label {
                font-size: 0.78rem;
                color: #64748b;
                text-transform: uppercase;
                letter-spacing: 0.04em;
                font-weight: 600;
            }
            .raha-stat .value {
                font-size: 1.25rem;
                font-weight: 800;
                color: #0b3b66;
                margin-top: 0.2rem;
            }
            .raha-section-title {
                color: #0b3b66;
                font-weight: 700;
                margin-top: 0.8rem;
                margin-bottom: 0.45rem;
            }
            .raha-sidebar-brand {
                padding: 0.4rem 0 0.7rem 0;
                border-bottom: 1px solid rgba(255,255,255,0.18);
                margin-bottom: 0.8rem;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_session_state() -> None:
    """Initialize minimal ephemeral session state defaults."""
    ensure_privacy_consents(st.session_state)
    st.session_state.setdefault("nav_section", NAV_SECTIONS[0])
    st.session_state.setdefault("chat_history", [])
    st.session_state.setdefault("checked_items", set())
    st.session_state.setdefault("pending_chat_prompt", None)
    if "trip_profile" not in st.session_state:
        st.session_state["trip_profile"] = {
            "destination": "Kashmir",
            "month": "January",
            "trip_days": 5,
            "cold_tolerance": "Low",
            "activities": ["Sightseeing", "Snow Activities"],
        }


def _create_or_refresh_plan(
    destination: str,
    month: str,
    trip_days: int,
    cold_tolerance: str,
    activities: list[str],
    fetch_weather: bool,
) -> tuple[bool, str]:
    """Validate inputs, optionally fetch verified live weather, and build plan."""
    valid_dest, dest_result = validate_destination_input(destination)
    if not valid_dest:
        return False, dest_result

    valid_days, days_msg = validate_trip_duration(trip_days)
    if not valid_days:
        return False, days_msg

    consents = ensure_privacy_consents(st.session_state)
    weather_info: dict[str, Any]
    if fetch_weather and consents.allow_external_weather_lookup:
        weather_info = fetch_verified_weather(dest_result)
    elif fetch_weather and not consents.allow_external_weather_lookup:
        weather_info = {
            "available": False,
            "source": "consent_disabled",
            "message": "External weather lookup is turned off in Privacy and Security. Showing general seasonal guidance.",
        }
    else:
        weather_info = {
            "available": False,
            "source": "not_requested",
            "message": "Showing general seasonal guidance (click 'Check Live Weather' inside My Winter Preparation to query a verified API).",
        }

    st.session_state["trip_profile"] = {
        "destination": dest_result,
        "month": month,
        "trip_days": int(trip_days),
        "cold_tolerance": cold_tolerance,
        "activities": list(activities),
    }
    st.session_state["prep_plan"] = generate_winter_plan(
        destination=dest_result,
        month=month,
        trip_days=int(trip_days),
        cold_tolerance=cold_tolerance,
        activities=list(activities),
        weather_info=weather_info,
    )
    # Reset checked boxes cleanly when destination/duration changes
    st.session_state["checked_items"] = set()
    for key in [k for k in list(st.session_state.keys()) if str(k).startswith("chk_")]:
        del st.session_state[key]
    return True, f"Winter preparation plan ready for {dest_result} ({month}, {int(trip_days)} days)."


def _get_active_plan() -> dict[str, Any]:
    """Return active preparation plan, lazily generating from default profile if needed."""
    if "prep_plan" not in st.session_state:
        profile = st.session_state["trip_profile"]
        st.session_state["prep_plan"] = generate_winter_plan(
            destination=profile["destination"],
            month=profile["month"],
            trip_days=profile["trip_days"],
            cold_tolerance=profile["cold_tolerance"],
            activities=profile["activities"],
        )
    return st.session_state["prep_plan"]


def _render_source_badge(text: str, tone: str = "ice") -> str:
    """Return safe HTML pill badge."""
    cls = {"ice": "badge-ice", "green": "badge-green", "amber": "badge-amber"}.get(tone, "badge-ice")
    return f'<span class="raha-badge {cls}">{_esc(text)}</span>'


def _render_weather_box(weather: dict[str, Any]) -> None:
    """Display either verified live weather or an honest fallback notice."""
    if weather.get("available"):
        st.markdown(
            f"""
            <div class="raha-card" style="border-left: 5px solid #16a34a;">
                {_render_source_badge(f"Verified Live Weather • {weather.get('source', '')}", "green")}
                <h4 style="margin-top:0.35rem;">Current Conditions — {_esc(weather.get('location_name', ''))}</h4>
                <p>
                    <strong>Temperature:</strong> {_esc(weather.get('temperature_c'))}°C &nbsp;|&nbsp;
                    <strong>Feels Like:</strong> {_esc(weather.get('feels_like_c'))}°C &nbsp;|&nbsp;
                    <strong>Condition:</strong> {_esc(weather.get('condition'))}<br>
                    <strong>Wind:</strong> {_esc(weather.get('wind_kmh'))} km/h &nbsp;|&nbsp;
                    <strong>Humidity:</strong> {_esc(weather.get('humidity_pct'))}%
                </p>
                <p style="font-size:0.84rem;">{_esc(weather.get('note', ''))}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f"""
            <div class="raha-card" style="border-left: 5px solid #d97706;">
                {_render_source_badge("General Seasonal Guidance — NOT Live Weather", "amber")}
                <p style="margin-top:0.3rem;">{_esc(weather.get('message', 'Live weather is unavailable.'))}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _trip_planner_form(key_prefix: str, show_weather_checkbox: bool = True) -> None:
    """Reusable trip input form with full validation."""
    flash_key = f"flash_success_{key_prefix}"
    if flash_key in st.session_state:
        st.success(st.session_state.pop(flash_key))
    profile = st.session_state["trip_profile"]
    with st.form(f"{key_prefix}_trip_form"):
        col1, col2 = st.columns(2)
        with col1:
            destination = st.text_input(
                "Travel Destination",
                value=profile.get("destination", "Kashmir"),
                placeholder="e.g., Kashmir, Manali, Shimla, Leh, Reykjavik, Banff",
                max_chars=100,
                help="City, hill station, or region you plan to visit.",
            )
            trip_days = st.number_input(
                "Trip Duration (days)",
                min_value=1,
                max_value=60,
                value=int(profile.get("trip_days", 5)),
                step=1,
            )
        with col2:
            month_idx = MONTHS.index(profile["month"]) if profile.get("month") in MONTHS else 0
            month = st.selectbox("Travel Month", options=MONTHS, index=month_idx)
            tol_idx = (
                COLD_TOLERANCE_LEVELS.index(profile["cold_tolerance"])
                if profile.get("cold_tolerance") in COLD_TOLERANCE_LEVELS
                else 0
            )
            cold_tolerance = st.select_slider(
                "Cold Tolerance",
                options=COLD_TOLERANCE_LEVELS,
                value=COLD_TOLERANCE_LEVELS[tol_idx],
                help="Low adds extra warmth recommendations for sensitive travelers.",
            )

        default_acts = [a for a in profile.get("activities", []) if a in AVAILABLE_ACTIVITIES]
        activities = st.multiselect(
            "Planned Activities",
            options=AVAILABLE_ACTIVITIES,
            default=default_acts or ["Sightseeing"],
        )

        fetch_weather = False
        if show_weather_checkbox:
            fetch_weather = st.checkbox(
                "Attempt verified live weather check (OpenWeatherMap / Open-Meteo)",
                value=False,
                help="Only queries an external API if reachable and permitted in Privacy & Security.",
            )

        submitted = st.form_submit_button(
            "❄️ Generate Personalized Winter Plan",
            type="primary",
            width="stretch",
        )

    if submitted:
        ok, message = _create_or_refresh_plan(
            destination=destination,
            month=month,
            trip_days=int(trip_days),
            cold_tolerance=cold_tolerance,
            activities=activities,
            fetch_weather=fetch_weather,
        )
        if ok:
            st.session_state[flash_key] = message
            st.rerun()
        else:
            st.error(message)


def render_home_dashboard() -> None:
    """Section 1: Premium winter hero, KPI strip, quick planner, and feature cards."""
    plan = _get_active_plan()
    cfg = get_config()

    st.markdown(
        f"""
        <div class="raha-hero">
            <span class="raha-badge" style="background:rgba(255,255,255,0.2);color:#fff;border:1px solid rgba(255,255,255,0.35);">
                ❄️ {_esc(APP_SUBTITLE)} • v{_esc(APP_VERSION)}
            </span>
            <h1>{_esc(APP_NAME)}</h1>
            <p>{_esc(APP_TAGLINE)} — Practical clothing, layering, packing, warm food, and cold-weather safety built especially for first-time winter travellers.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.markdown(
            f'<div class="raha-stat"><div class="label">Destination</div><div class="value">{_esc(plan["destination"])}</div></div>',
            unsafe_allow_html=True,
        )
    with k2:
        st.markdown(
            f'<div class="raha-stat"><div class="label">Month & Length</div><div class="value">{_esc(plan["month"][:3])} • {plan["trip_days"]}d</div></div>',
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            f'<div class="raha-stat"><div class="label">Prep Tier</div><div class="value">{_esc(plan["cold_tolerance"])} Tol.</div></div>',
            unsafe_allow_html=True,
        )
    with k4:
        st.markdown(
            f'<div class="raha-stat"><div class="label">Checklist Items</div><div class="value">{len(plan["packing_checklist"])}</div></div>',
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)
    left, right = st.columns([1.35, 1])

    with left:
        st.subheader("Plan Your Winter Trip")
        _trip_planner_form("home", show_weather_checkbox=True)

    with right:
        st.subheader("Quick Highlights")
        st.markdown(
            f"""
            <div class="raha-card">
                {_render_source_badge(plan["data_source_label"], "amber")}
                <h4>{_esc(plan["severity_label"])}</h4>
                <p>{_esc(plan["seasonal_note"])}</p>
                <p><strong>Local Tip:</strong> {_esc(plan["local_tip"])}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        bedrock_badge = (
            _render_source_badge("AWS Env Detected (Verify in Privacy)", "green")
            if cfg.aws_credentials_env_present
            else _render_source_badge("Local Fallback Active (No AWS Creds)", "amber")
        )
        st.markdown(
            f"""
            <div class="raha-card">
                {bedrock_badge}
                <h4>What Raha-AI Helps With</h4>
                <p>• Thermal wear, jackets, gloves, socks & snow boots<br>
                   • 3-layer clothing education & time-of-day outfits<br>
                   • Ask Raha chatbot & warm meal discovery<br>
                   • Privacy-first session-only storage</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.subheader("Explore Sections")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            '<div class="raha-card"><h4>🧳 My Winter Preparation</h4><p>View morning/afternoon/night outfits, core gear, and activity-specific advice.</p></div>',
            unsafe_allow_html=True,
        )
        if st.button("Open My Preparation", key="home_go_prep", width="stretch"):
            st.session_state["nav_section"] = NAV_SECTIONS[1]
            st.rerun()
    with c2:
        st.markdown(
            '<div class="raha-card"><h4>💬 Ask Raha – AI Chatbot</h4><p>Ask practical cold-weather questions with honest Bedrock or local fallback badges.</p></div>',
            unsafe_allow_html=True,
        )
        if st.button("Open Ask Raha", key="home_go_chat", width="stretch"):
            st.session_state["nav_section"] = NAV_SECTIONS[4]
            st.rerun()
    with c3:
        st.markdown(
            '<div class="raha-card"><h4>🍲 Food Near Me</h4><p>Browse warm winter meals or opt in to search verified nearby restaurants.</p></div>',
            unsafe_allow_html=True,
        )
        if st.button("Open Food Near Me", key="home_go_food", width="stretch"):
            st.session_state["nav_section"] = NAV_SECTIONS[5]
            st.rerun()


def render_winter_preparation() -> None:
    """Section 2: Personalized winter preparation dashboard."""
    st.title("🧳 My Winter Preparation")
    st.caption("Tailored recommendations based on your destination, travel month, duration, cold tolerance, and activities.")

    with st.expander("Update Trip Details", expanded=False):
        _trip_planner_form("prep", show_weather_checkbox=True)

    plan = _get_active_plan()

    col_btn, col_info = st.columns([1, 2.2])
    with col_btn:
        if st.button("Check Verified Live Weather", width="stretch"):
            consents = ensure_privacy_consents(st.session_state)
            if not consents.allow_external_weather_lookup:
                st.warning("External weather lookups are disabled in Privacy & Security settings.")
            else:
                with st.spinner("Checking verified weather API..."):
                    w_info = fetch_verified_weather(plan["destination"])
                plan["weather_info"] = w_info
                st.session_state["prep_plan"] = plan
    with col_info:
        st.info(
            f"**Preparation Tier:** {plan['severity_label']} "
            f"(Seasonal baseline: {plan['base_severity_label']} • Adjusted for **{plan['cold_tolerance']}** cold tolerance)"
        )

    _render_weather_box(plan.get("weather_info", {}))

    if plan.get("matched_profile_name"):
        st.markdown(
            f"""
            <div class="raha-card">
                {_render_source_badge("Curated Seasonal Profile", "ice")}
                {_render_source_badge(plan["matched_region"], "ice")}
                <h4>{_esc(plan["matched_profile_name"])} — {_esc(plan["month"])}</h4>
                <p>{_esc(plan["seasonal_note"])}</p>
                {f"<p><strong>Altitude Note:</strong> {_esc(plan['altitude_note'])}</p>" if plan.get("altitude_note") else ""}
                <p><strong>Traveller Tip:</strong> {_esc(plan["local_tip"])}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f"""
            <div class="raha-card">
                {_render_source_badge("General Seasonal Guidance", "amber")}
                <h4>{_esc(plan["destination"])} — {_esc(plan["month"])}</h4>
                <p>{_esc(plan["seasonal_note"])}</p>
                <p><strong>Traveller Tip:</strong> {_esc(plan["local_tip"])}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.subheader("Recommended Core Winter Gear")
    gear_cols = st.columns(2)
    for idx, (category, details) in enumerate(plan["core_clothing"].items()):
        with gear_cols[idx % 2]:
            st.markdown(
                f"""
                <div class="raha-card">
                    <h4>{_esc(category)}</h4>
                    <p><strong>{_esc(details["item"])}</strong></p>
                    <p>{_esc(details["why"])}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.subheader("What to Wear: Morning, Afternoon & Night")
    tod_cols = st.columns(3)
    for col, entry in zip(tod_cols, plan["outfits_by_time"]):
        with col:
            st.markdown(
                f"""
                <div class="raha-card">
                    <h4>{_esc(entry["period"])}</h4>
                    <p>{_esc(entry["outfit"])}</p>
                    <p style="font-size:0.86rem;"><em>Tip: {_esc(entry["tip"])}</em></p>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.subheader("Recommendations by Selected Activity")
    for act_name, tips in plan["activity_gear"].items():
        with st.expander(f"🎯 {act_name}", expanded=True):
            for tip in tips:
                st.markdown(f"- {tip}")

    st.subheader("Daily Winter Preparation Plan")
    for day_item in plan["daily_prep"]:
        st.markdown(
            f"""
            <div class="raha-card">
                <h4>{_esc(day_item["day"])}</h4>
                <p>{_esc(day_item["plan"])}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_layering_guide() -> None:
    """Section 3: Three-layer system, thermal wear usage, and extremity protection."""
    plan = _get_active_plan()
    st.title("🧥 Clothing and Layering Guide")
    st.caption("Learn the science-backed winter dressing system made simple for first-time travellers.")

    st.subheader("The Three-Layer Clothing System")
    cols = st.columns(3)
    icons = ["1️⃣", "2️⃣", "3️⃣"]
    for col, icon, layer in zip(cols, icons, get_three_layer_guide()):
        with col:
            st.markdown(
                f"""
                <div class="raha-card">
                    {_render_source_badge(f"{icon} Essential Layer", "ice")}
                    <h4>{_esc(layer["layer"])}</h4>
                    <p><strong>Purpose:</strong> {_esc(layer["purpose"])}</p>
                    <p><strong>Best Fabrics:</strong> {_esc(layer["recommended_fabrics"])}</p>
                    <p><strong>Avoid:</strong> {_esc(layer["avoid"])}</p>
                    <p><strong>Fit Tip:</strong> {_esc(layer["fit_tip"])}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.subheader("How to Use Thermal Wear Effectively")
    with st.container(border=True):
        for tip in get_thermal_usage_tips():
            st.markdown(f"- {tip}")

    st.subheader(f"Protecting Hands, Feet, Face & Ears ({plan['severity_label']})")
    ext_cols = st.columns(2)
    for idx, item in enumerate(get_extremity_protection_guide(plan["effective_severity"])):
        with ext_cols[idx % 2]:
            st.markdown(
                f"""
                <div class="raha-card">
                    <h4>{_esc(item["area"])}</h4>
                    <p><strong>Recommended:</strong> {_esc(item["recommendation"])}</p>
                    <p style="font-size:0.86rem;"><em>Tip: {_esc(item["tip"])}</em></p>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.subheader("Why First-Time Travellers Should Skip Cotton & Denim")
    st.warning(
        "Cotton T-shirts and regular denim jeans absorb sweat and melting snow, then lose their insulating "
        "ability rapidly. Choose **merino wool or synthetic thermals** next to your skin and **quick-dry "
        "or waterproof outer pants** for snow days."
    )


def render_packing_checklist() -> None:
    """Section 4: Interactive duration-scaled checklist, shopping list & downloads."""
    plan = _get_active_plan()
    cfg = get_config()
    st.title("✅ Winter Packing Checklist")
    st.caption(
        f"Generated for **{plan['destination']}** • **{plan['month']}** • **{plan['trip_days']} days** • "
        f"**{plan['cold_tolerance']}** cold tolerance ({plan['severity_label']})."
    )

    checklist = plan["packing_checklist"]
    checked_set: set[str] = st.session_state.setdefault("checked_items", set())
    total_items = len(checklist)

    top_a, top_b, top_c = st.columns([2, 1, 1])
    with top_a:
        done_count = sum(
            1
            for i, e in enumerate(checklist)
            if f"{e['category']}::{e['item']}::{i}" in checked_set
        )
        progress_val = done_count / total_items if total_items else 0.0
        st.progress(progress_val, text=f"Packed {done_count} of {total_items} items ({int(progress_val * 100)}%)")
    with top_b:
        if st.button("Select All", width="stretch"):
            st.session_state["checked_items"] = {
                f"{e['category']}::{e['item']}::{i}" for i, e in enumerate(checklist)
            }
            for i in range(total_items):
                st.session_state[f"chk_{i}_{plan['destination']}"] = True
            st.rerun()
    with top_c:
        if st.button("Reset Checks", width="stretch"):
            st.session_state["checked_items"] = set()
            for i in range(total_items):
                st.session_state[f"chk_{i}_{plan['destination']}"] = False
            st.rerun()

    # Interactive grouped checklist
    categories: dict[str, list[tuple[int, dict[str, Any]]]] = {}
    for idx, entry in enumerate(checklist):
        categories.setdefault(entry["category"], []).append((idx, entry))

    for cat_name, entries in categories.items():
        with st.expander(f"📦 {cat_name} ({len(entries)} items)", expanded=True):
            for idx, entry in entries:
                item_key = f"{entry['category']}::{entry['item']}::{idx}"
                chk_key = f"chk_{idx}_{plan['destination']}"
                if chk_key not in st.session_state:
                    st.session_state[chk_key] = item_key in checked_set
                label = f"{entry['item']} — **{entry['qty']}** *({entry['priority']})*"
                val = st.checkbox(label, key=chk_key)
                if val:
                    checked_set.add(item_key)
                else:
                    checked_set.discard(item_key)
    st.session_state["checked_items"] = checked_set

    st.subheader("Download & Export Checklist")
    md_text = format_checklist_markdown(plan, checked_set)
    csv_text = format_checklist_csv(plan, checked_set)
    slug = "".join(c if c.isalnum() else "_" for c in plan["destination"].lower()).strip("_") or "trip"

    d1, d2, d3 = st.columns(3)
    with d1:
        st.download_button(
            "⬇️ Download Markdown (.md)",
            data=md_text,
            file_name=f"raha_ai_packing_{slug}.md",
            mime="text/markdown",
            width="stretch",
        )
    with d2:
        st.download_button(
            "⬇️ Download CSV (.csv)",
            data=csv_text,
            file_name=f"raha_ai_packing_{slug}.csv",
            mime="text/csv",
            width="stretch",
        )
    with d3:
        if cfg.s3_bucket_configured:
            if st.button("☁️ Save Copy to AWS S3", width="stretch"):
                res = upload_checklist_to_s3(md_text, plan["destination"])
                if res.get("ok"):
                    st.success(f"Uploaded encrypted checklist to s3://{res['bucket']}/{res['key']}")
                else:
                    st.error(res.get("error", "S3 upload failed."))
        else:
            st.caption("AWS S3 export available when `AWS_S3_BUCKET` is set.")

    st.subheader("Essential Winter Shopping Checklist")
    shop_df = pd.DataFrame(plan["shopping_checklist"]).rename(
        columns={"item": "Item to Buy", "what_to_look_for": "What to Look For"}
    )
    st.dataframe(shop_df, hide_index=True, width="stretch")


def render_ask_raha() -> None:
    """Section 5: Interactive Ask Raha chatbot with honest Bedrock vs fallback labeling."""
    st.title("💬 Ask Raha – AI Chatbot")
    consents = ensure_privacy_consents(st.session_state)
    cfg = get_config()

    st.caption(
        "Your friendly winter travel companion. Responses stay strictly in session memory "
        "and are never saved to a database by default."
    )

    # Honest engine status strip
    c_status, c_clear = st.columns([3, 1])
    with c_status:
        if cfg.aws_credentials_env_present:
            st.markdown(
                _render_source_badge(
                    f"AWS Bedrock Configured ({cfg.bedrock_model_id}) — Falls back honestly if unreachable",
                    "green",
                ),
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                _render_source_badge(
                    "Local Fallback Mode (Rule-Based Assistant — Not Generative AI)",
                    "amber",
                ),
                unsafe_allow_html=True,
            )
        pers_label = "Trip personalization: ON" if consents.personalize_chatbot else "Trip personalization: OFF (privacy mode)"
        st.caption(f"{pers_label} • Change anytime in **Privacy and Security**.")
    with c_clear:
        if st.button("🗑️ Clear Chat", width="stretch"):
            clear_chat_history(st.session_state)
            st.rerun()

    # Quick starter question chips
    with st.expander("💡 Quick Questions You Can Ask", expanded=not st.session_state["chat_history"]):
        suggestions = get_suggested_questions()
        s_cols = st.columns(2)
        for i, q_text in enumerate(suggestions):
            with s_cols[i % 2]:
                if st.button(q_text, key=f"starter_q_{i}", width="stretch"):
                    st.session_state["pending_chat_prompt"] = q_text
                    st.rerun()

    # Render conversation history
    history: list[dict[str, Any]] = st.session_state["chat_history"]
    if not history:
        with st.chat_message("assistant", avatar="❄️"):
            st.markdown(
                "Hello! I'm **Raha**, your winter travel companion. Ask me what to pack, "
                "how to layer your clothes, which snow boots to choose, what to eat in cold weather, "
                "or how to stay safe in freezing conditions."
            )

    for turn in history:
        avatar = "🧳" if turn["role"] == "user" else "❄️"
        with st.chat_message(turn["role"], avatar=avatar):
            st.markdown(turn["content"])
            if turn["role"] == "assistant" and turn.get("source_label"):
                tone = "green" if turn.get("source") == "aws_bedrock" else "amber"
                st.markdown(_render_source_badge(turn["source_label"], tone), unsafe_allow_html=True)
                if turn.get("error_note"):
                    st.caption(f"Bedrock fallback note: {turn['error_note']}")

    # Show follow-up buttons from the latest assistant reply
    if history and history[-1]["role"] == "assistant" and history[-1].get("follow_ups"):
        st.caption("Suggested follow-ups:")
        f_cols = st.columns(min(3, len(history[-1]["follow_ups"])))
        for idx, f_prompt in enumerate(history[-1]["follow_ups"][:3]):
            with f_cols[idx]:
                if st.button(f_prompt, key=f"followup_{len(history)}_{idx}", width="stretch"):
                    st.session_state["pending_chat_prompt"] = f_prompt
                    st.rerun()

    typed_prompt = st.chat_input("Ask a winter travel question...")
    prompt = typed_prompt or st.session_state.pop("pending_chat_prompt", None)

    if prompt:
        history.append({"role": "user", "content": prompt})
        trip_ctx = st.session_state.get("trip_profile") if consents.personalize_chatbot else None
        with st.spinner("Raha is preparing your answer..."):
            result = ask_raha(
                question=prompt,
                history=[{"role": m["role"], "content": m["content"]} for m in history[:-1]],
                trip_context=trip_ctx,
                prefer_bedrock=True,
            )
        history.append(
            {
                "role": "assistant",
                "content": result["reply"],
                "source": result["source"],
                "source_label": result["source_label"],
                "follow_ups": result["follow_ups"],
                "error_note": result.get("error_note", ""),
            }
        )
        st.session_state["chat_history"] = history
        st.rerun()


def render_food_near_me() -> None:
    """Section 6: Honest Food Near Me discovery with consent-based verified places."""
    st.title("🍲 Food Near Me")
    st.caption(
        "Discover comforting warm winter meals and, when you opt in, search real mapped restaurants "
        "through Geoapify or OpenStreetMap. Raha-AI never invents restaurant names, ratings, prices, or hours."
    )

    consents = ensure_privacy_consents(st.session_state)
    default_area = st.session_state.get("food_search_area") or st.session_state["trip_profile"]["destination"]

    with st.container(border=True):
        c1, c2, c3 = st.columns([1.6, 1.2, 1])
        with c1:
            area_query = st.text_input(
                "Destination or Area (manual entry)",
                value=default_area,
                placeholder="e.g., Dal Lake Srinagar, Mall Road Manali, Reykjavik",
                max_chars=100,
            )
        with c2:
            food_keyword = st.text_input(
                "Search Food or Dish (optional)",
                value="",
                placeholder="e.g., soup, tea, noodle, kahwa",
                max_chars=60,
            )
        with c3:
            dietary = st.selectbox("Dietary Preference", options=DIETARY_OPTIONS, index=0)

        consent_toggle = st.checkbox(
            "I consent to sending this manually entered area name to an external places API (Geoapify / OpenStreetMap) to find real restaurants.",
            value=consents.allow_location_area_lookup,
            help="Precise GPS coordinates are never collected. You can revoke this anytime.",
        )
        consents.allow_location_area_lookup = consent_toggle
        st.session_state["privacy_consents"] = consents

        b1, b2 = st.columns([1.2, 1])
        with b1:
            do_search = st.button("🔎 Search Verified Nearby Restaurants", type="primary", width="stretch")
        with b2:
            if st.button("Clear Food Search Data", width="stretch"):
                clear_food_search_data(st.session_state)
                st.rerun()

    if do_search:
        st.session_state["food_search_area"] = area_query.strip()
        with st.spinner("Searching verified external places source..."):
            res = search_nearby_restaurants(
                area_query=area_query,
                consent_granted=consent_toggle,
                dietary=dietary,
                search_query=food_keyword,
            )
        st.session_state["food_results"] = res

    food_res = st.session_state.get("food_results")
    if food_res:
        st.subheader("Verified Restaurant Listings")
        if food_res.get("available") and food_res.get("places"):
            st.success(food_res["message"])
            st.caption(
                "Source: " + food_res.get("source", "") +
                " — Only verified fields returned by the API are displayed (no invented ratings, prices, or hours)."
            )
            p_cols = st.columns(2)
            for idx, place in enumerate(food_res["places"]):
                with p_cols[idx % 2]:
                    links = []
                    if place.get("website"):
                        links.append(f'<a href="{_esc(place["website"])}" target="_blank" rel="noopener">Website</a>')
                    if place.get("map_url"):
                        links.append(f'<a href="{_esc(place["map_url"])}" target="_blank" rel="noopener">View on Map</a>')
                    link_html = " &nbsp;•&nbsp; ".join(links) if links else "No website listed in source"
                    st.markdown(
                        f"""
                        <div class="raha-card">
                            {_render_source_badge(place["source_label"], "green")}
                            <h4>{_esc(place["name"])}</h4>
                            <p><strong>Address / Area:</strong> {_esc(place["address"])}</p>
                            <p><strong>Cuisine:</strong> {_esc(place["cuisine"])}</p>
                            <p style="font-size:0.86rem;">{link_html}</p>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
        else:
            st.warning(food_res.get("message", "No verified nearby listings available right now."))

    st.subheader("Warm Winter Food, Soup & Beverage Suggestions")
    st.markdown(
        _render_source_badge("General Food Suggestions — NOT Live Restaurant Listings", "amber"),
        unsafe_allow_html=True,
    )
    suggestions = get_general_food_suggestions(
        destination=area_query,
        dietary=dietary,
        search_query=food_keyword,
    )
    if not suggestions:
        st.info("No general food suggestions matched that keyword and dietary filter. Try clearing the search box.")
    else:
        f_cols = st.columns(3)
        for idx, food in enumerate(suggestions):
            with f_cols[idx % 3]:
                diet_tone = "green" if food["dietary"] == "Vegetarian" else "ice"
                vegan_pill = _render_source_badge("Vegan", "green") if food["vegan"] else ""
                st.markdown(
                    f"""
                    <div class="raha-card">
                        {_render_source_badge(food["category"], "ice")}
                        {_render_source_badge(food["dietary"], diet_tone)}
                        {vegan_pill}
                        <h4>{_esc(food["name"])}</h4>
                        <p>{_esc(food["why_good_in_winter"])}</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


def render_safety_guide() -> None:
    """Section 7: Cold-weather safety, emergency tips, and first-time snow guidance."""
    plan = _get_active_plan()
    tips = get_safety_tips(plan["effective_severity"])

    st.title("🛡️ Winter Safety Guide")
    st.caption(f"Practical cold-weather protection for **{plan['destination']}** ({plan['severity_label']}).")

    st.info(
        "**Safety Notice:** Raha-AI provides general winter travel preparedness tips only — "
        "it does **not** provide medical diagnoses or replace local emergency services."
    )

    tab1, tab2, tab3 = st.tabs(["Daily Cold Safety", "First-Time Snow Tips", "Emergency Warning Signs"])
    with tab1:
        with st.container(border=True):
            for t in tips["daily_safety"]:
                st.markdown(f"- {t}")
    with tab2:
        with st.container(border=True):
            for t in tips["first_time_snow"]:
                st.markdown(f"- {t}")
    with tab3:
        st.error("If someone experiences severe cold symptoms, act calmly and seek emergency medical help.")
        with st.container(border=True):
            for t in tips["emergency_guidance"]:
                st.markdown(f"- {t}")


def render_privacy_security() -> None:
    """Section 8: Dedicated Privacy, Consent, Data Inventory & AWS Verification page."""
    st.title("🔒 Privacy and Security")
    st.caption("Privacy-by-design controls, honest data inventory, deletion actions, and live AWS verification.")

    consents = ensure_privacy_consents(st.session_state)

    st.subheader("Your Consent Controls (Session Memory Only)")
    with st.container(border=True):
        consents.personalize_chatbot = st.toggle(
            "Allow Ask Raha to personalize answers with my current trip details",
            value=consents.personalize_chatbot,
            help="When off, Ask Raha receives only the question you type.",
        )
        consents.allow_external_weather_lookup = st.toggle(
            "Allow optional live weather API lookups for my destination",
            value=consents.allow_external_weather_lookup,
            help="Uses OpenWeatherMap (if configured) or Open-Meteo.",
        )
        consents.allow_location_area_lookup = st.toggle(
            "Allow Food Near Me to send my manually entered area to a places API",
            value=consents.allow_location_area_lookup,
            help="Off by default. Precise GPS coordinates are never collected.",
        )
        st.session_state["privacy_consents"] = consents

    st.subheader("Data Deletion & Session Controls")
    d1, d2, d3 = st.columns(3)
    with d1:
        if st.button("Clear Ask Raha History", width="stretch"):
            clear_chat_history(st.session_state)
            st.success("Conversation history cleared from session memory.")
    with d2:
        if st.button("Delete Saved Preferences", width="stretch"):
            delete_saved_preferences(st.session_state)
            st.success("Session preferences and checklist checks deleted.")
            st.rerun()
    with d3:
        if st.button("Wipe Entire Session Data", type="primary", width="stretch"):
            removed = clear_session_data(st.session_state)
            st.success(f"Cleared {len(removed)} session item(s). Starting fresh.")
            st.rerun()

    st.subheader("What Data Raha-AI Collects (and Never Collects)")
    st.dataframe(pd.DataFrame(DATA_INVENTORY), hide_index=True, width="stretch")

    st.subheader("Live AWS Connection Verification")
    cfg = get_config()
    st.markdown(
        f"- **Configured AWS Region:** `{cfg.aws_region}`\n"
        f"- **Configured Bedrock Model ID:** `{cfg.bedrock_model_id}`\n"
        f"- **AWS Env Credentials Detected:** `{'Yes' if cfg.aws_credentials_env_present else 'No'}`\n"
        f"- **Optional S3 Export Bucket Configured:** `{'Yes' if cfg.s3_bucket_configured else 'No'}`\n"
        f"- **API Keys Logged or Exposed:** `Never (loaded via environment variables only)`"
    )
    if st.button("Verify AWS Identity (Live STS Call)", width="content"):
        with st.spinner("Contacting AWS STS..."):
            status = verify_aws_identity()
        st.session_state["aws_status_result"] = status

    aws_res = st.session_state.get("aws_status_result")
    if aws_res:
        if aws_res.get("connected"):
            st.success(f"**{aws_res['status_label']}** — {aws_res['message']}")
        else:
            st.warning(f"**{aws_res['status_label']}** — {aws_res['message']}")

    st.subheader("Privacy Policy")
    for heading, body in PRIVACY_POLICY_SECTIONS:
        with st.expander(heading, expanded=False):
            st.write(body)


def render_about() -> None:
    """Section 9: Project vision, honest AWS architecture, and AI assistance disclosure."""
    st.title("ℹ️ About Raha-AI")
    st.markdown(
        f"""
        <div class="raha-card">
            {_render_source_badge(APP_SUBTITLE, "ice")}
            {_render_source_badge(f"Version {APP_VERSION}", "ice")}
            <h3>{_esc(APP_NAME)} — {_esc(APP_TAGLINE)}</h3>
            <p>
                Visiting a snowy or sub-zero destination for the first time can be overwhelming.
                <strong>Raha-AI</strong> turns complex winter travel preparation into clear, personalized,
                step-by-step guidance covering clothing layers, packing quantities, extremity protection,
                warm foods, daily prep, and cold-weather safety — with honesty and privacy built in.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.subheader("AWS Architecture (Honest Overview)")
    for row in get_aws_architecture_summary():
        st.markdown(
            f"""
            <div class="raha-card">
                <h4>{_esc(row["service"])}</h4>
                <p><strong>Purpose:</strong> {_esc(row["purpose"])}</p>
                <p><strong>Current Status:</strong> {_esc(row["status_note"])}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.subheader("Technology Stack & Honesty Principles")
    st.markdown(
        "- **Frontend & Dashboard:** Python + Streamlit\n"
        "- **Cloud AI & Optional Backend:** AWS (`boto3` → Amazon Bedrock Converse API, optional S3 export, companion AWS Lambda handler)\n"
        "- **Weather & Places:** Verified OpenWeatherMap / Open-Meteo and Geoapify / OpenStreetMap when reachable — never fabricated\n"
        "- **Data Handling:** Minimal, session-only by default, explicit consent toggles, zero hardcoded secrets\n"
        "- **AI Development Disclosure:** This hackathon project was developed with AI coding assistance and uses Amazon Bedrock when enabled, with a clearly labeled local rule-based fallback when AWS credentials are unavailable."
    )


def main() -> None:
    """Application entrypoint."""
    st.set_page_config(
        page_title="Raha-AI | Winter Travel Companion",
        page_icon="❄️",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_winter_theme()
    init_session_state()

    with st.sidebar:
        st.markdown(
            f"""
            <div class="raha-sidebar-brand">
                <div style="font-size:1.55rem;font-weight:800;">❄️ {_esc(APP_NAME)}</div>
                <div style="font-size:0.84rem;opacity:0.9;">{_esc(APP_TAGLINE)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        current_idx = (
            NAV_SECTIONS.index(st.session_state["nav_section"])
            if st.session_state.get("nav_section") in NAV_SECTIONS
            else 0
        )
        choice = st.radio(
            "Navigation",
            options=NAV_SECTIONS,
            index=current_idx,
            label_visibility="collapsed",
        )
        st.session_state["nav_section"] = choice

        st.markdown("---")
        profile = st.session_state.get("trip_profile", {})
        st.caption(
            f"**Active Trip:** {profile.get('destination', 'Not set')} • "
            f"{profile.get('month', '')} • {profile.get('trip_days', '')}d"
        )
        if st.button("Reset Session", key="sidebar_reset_btn", width="stretch"):
            clear_session_data(st.session_state)
            st.rerun()

    handlers = {
        NAV_SECTIONS[0]: render_home_dashboard,
        NAV_SECTIONS[1]: render_winter_preparation,
        NAV_SECTIONS[2]: render_layering_guide,
        NAV_SECTIONS[3]: render_packing_checklist,
        NAV_SECTIONS[4]: render_ask_raha,
        NAV_SECTIONS[5]: render_food_near_me,
        NAV_SECTIONS[6]: render_safety_guide,
        NAV_SECTIONS[7]: render_privacy_security,
        NAV_SECTIONS[8]: render_about,
    }
    handlers[st.session_state["nav_section"]]()


if __name__ == "__main__":
    main()
