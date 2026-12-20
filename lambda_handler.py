"""AWS Lambda handler for Raha-AI serverless winter preparation API.

Deploy behind Amazon API Gateway (HTTP API or REST API) to expose the core
Raha-AI recommendation engine as a lightweight, stateless serverless endpoint.
This handler uses zero persistent storage and never logs sensitive user data.
"""

from __future__ import annotations

import json
from typing import Any

from config import COLD_TOLERANCE_LEVELS, MONTHS
from privacy import sanitize_error_message, validate_destination_input, validate_trip_duration
from recommendations import generate_winter_plan


def _json_response(status_code: int, body: dict[str, Any]) -> dict[str, Any]:
    """Build an API Gateway-compatible HTTP JSON response."""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Cache-Control": "no-store",
        },
        "body": json.dumps(body),
    }


def lambda_handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    """Handle POST requests to generate a personalized winter preparation plan.

    Expected JSON payload:
    {
        "destination": "Kashmir",
        "month": "January",
        "trip_days": 5,
        "cold_tolerance": "Low",
        "activities": ["Sightseeing", "Snow Activities"]
    }
    """
    try:
        raw_body = event.get("body", event) if isinstance(event, dict) else {}
        if isinstance(raw_body, str):
            payload = json.loads(raw_body) if raw_body.strip() else {}
        elif isinstance(raw_body, dict):
            payload = raw_body
        else:
            return _json_response(400, {"error": "Invalid request body format."})

        valid_dest, dest_msg = validate_destination_input(str(payload.get("destination", "")))
        if not valid_dest:
            return _json_response(400, {"error": dest_msg})

        month = str(payload.get("month", "January")).strip()
        if month not in MONTHS:
            return _json_response(400, {"error": f"Invalid month. Choose one of: {', '.join(MONTHS)}"})

        valid_days, days_msg = validate_trip_duration(payload.get("trip_days", 5))
        if not valid_days:
            return _json_response(400, {"error": days_msg})

        cold_tolerance = str(payload.get("cold_tolerance", "Medium")).strip()
        if cold_tolerance not in COLD_TOLERANCE_LEVELS:
            return _json_response(
                400,
                {"error": f"Invalid cold_tolerance. Choose one of: {', '.join(COLD_TOLERANCE_LEVELS)}"},
            )

        activities = payload.get("activities", ["Sightseeing"])
        if not isinstance(activities, list):
            return _json_response(400, {"error": "activities must be a list of strings."})
        clean_activities = [str(a).strip() for a in activities if str(a).strip()]

        plan = generate_winter_plan(
            destination=dest_msg,
            month=month,
            trip_days=int(payload.get("trip_days", 5)),
            cold_tolerance=cold_tolerance,
            activities=clean_activities,
        )
        return _json_response(200, {"ok": True, "plan": plan})

    except json.JSONDecodeError:
        return _json_response(400, {"error": "Request body must be valid JSON."})
    except Exception as exc:
        return _json_response(500, {"error": sanitize_error_message(f"Internal error: {exc}")})
