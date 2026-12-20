"""Automated test suite for Raha-AI.

Covers:
- Input validation & privacy/security helpers
- Personalized recommendation engine & checklist exports
- Ask Raha chatbot (all key winter prompts, medical guardrails, unrelated
  queries, fallback honesty label, mocked AWS Bedrock success & failure)
- Food Near Me (consent gating, dietary filters, honest fallback, mocked
  Geoapify & OpenStreetMap responses and error handling)
- AWS integration (missing credentials, mocked STS, Bedrock Converse, S3)
- Serverless AWS Lambda handler
- Streamlit AppTest smoke test across all 9 navigation sections
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import aws_integration
import chatbot
import food_recommendations
import lambda_handler
import privacy
import recommendations


# ---------------------------------------------------------------------------
# Privacy & Validation Tests
# ---------------------------------------------------------------------------
def test_validate_destination_input():
    ok, val = privacy.validate_destination_input("  Kashmir  ")
    assert ok is True
    assert val == "Kashmir"

    assert privacy.validate_destination_input("")[0] is False
    assert privacy.validate_destination_input("A")[0] is False
    assert privacy.validate_destination_input("12345")[0] is False
    assert privacy.validate_destination_input("x" * 120)[0] is False


def test_validate_trip_duration():
    assert privacy.validate_trip_duration(5)[0] is True
    assert privacy.validate_trip_duration(0)[0] is False
    assert privacy.validate_trip_duration(61)[0] is False
    assert privacy.validate_trip_duration("abc")[0] is False


def test_secret_masking_and_error_sanitization():
    assert privacy.mask_secret("") == "Not set"
    assert privacy.mask_secret("abcd12345678") == "********5678"

    fake_aws_key = "AKIA" + "IOSFODNN7EXAMPLE"
    raw = f"Failed call to https://api.example.com?apiKey=SECRET123&city=Leh with {fake_aws_key}"
    cleaned = privacy.sanitize_error_message(raw)
    assert "SECRET123" not in cleaned
    assert fake_aws_key not in cleaned
    assert "[REDACTED]" in cleaned
    assert "[REDACTED_KEY]" in cleaned


def test_session_clear_and_delete_preferences():
    state = {
        "trip_profile": {"destination": "Manali"},
        "prep_plan": {"x": 1},
        "chat_history": [{"role": "user", "content": "hi"}],
        "checked_items": {"item1"},
        "chk_0_Manali": True,
        "food_results": {"places": []},
        "unrelated_key": "keep_me",
    }
    removed = privacy.clear_session_data(state)
    assert "trip_profile" in removed
    assert "chat_history" in removed
    assert "chk_0_Manali" in removed
    assert "chk_0_Manali" not in state
    assert "unrelated_key" in state

    state2 = {"trip_profile": {"destination": "Shimla"}, "checked_items": {"a"}, "chk_1_Shimla": True}
    assert privacy.delete_saved_preferences(state2) is True
    assert "trip_profile" not in state2
    assert "chk_1_Shimla" not in state2


# ---------------------------------------------------------------------------
# Recommendations Engine Tests
# ---------------------------------------------------------------------------
def test_generate_winter_plan_kashmir_january():
    plan = recommendations.generate_winter_plan(
        destination="Kashmir",
        month="January",
        trip_days=5,
        cold_tolerance="Low",
        activities=["Sightseeing", "Snow Activities", "Hiking"],
    )
    assert plan["effective_severity"] == "extreme"
    assert "NOT live weather" in plan["data_source_label"]
    for category in ("Thermal Wear", "Jackets", "Gloves", "Socks", "Footwear"):
        assert category in plan["core_clothing"]
    assert len(plan["three_layer_guide"]) == 3
    assert len(plan["outfits_by_time"]) == 3
    assert "Snow Activities" in plan["activity_gear"]
    assert "Hiking" in plan["activity_gear"]
    assert len(plan["packing_checklist"]) >= 18
    assert len(plan["daily_prep"]) == 5


def test_generate_winter_plan_unknown_destination_honest_fallback():
    plan = recommendations.generate_winter_plan(
        destination="Imaginary Mountain Town",
        month="December",
        trip_days=3,
        cold_tolerance="Medium",
        activities=["Sightseeing"],
    )
    assert plan["matched_profile_name"] is None
    assert "no curated local climate profile" in plan["seasonal_note"].lower()
    assert plan["weather_info"]["available"] is False


def test_southern_hemisphere_queenstown_season():
    july_plan = recommendations.generate_winter_plan("Queenstown", "July", 4, "Medium", ["Sightseeing"])
    jan_plan = recommendations.generate_winter_plan("Queenstown", "January", 4, "Medium", ["Sightseeing"])
    assert july_plan["base_severity"] in {"very_cold", "cold"}
    assert jan_plan["base_severity"] == "mild_cool"


def test_checklist_exports_markdown_and_csv():
    plan = recommendations.generate_winter_plan("Manali", "January", 4, "Medium", ["Sightseeing"])
    first = plan["packing_checklist"][0]
    checked = {f"{first['category']}::{first['item']}::0"}
    md = recommendations.format_checklist_markdown(plan, checked)
    csv_out = recommendations.format_checklist_csv(plan, checked)
    assert "- [x]" in md
    assert "Manali" in md
    assert "Yes," in csv_out
    assert "Category,Item,Quantity,Priority" in csv_out


def test_weather_api_error_never_invents_temperatures():
    with patch("recommendations.requests.get", side_effect=recommendations.requests.ConnectionError("offline")):
        res = recommendations.fetch_verified_weather("Kashmir")
    assert res["available"] is False
    assert "temperature_c" not in res
    assert "seasonal guidance" in res["message"].lower()


def test_weather_api_mocked_open_meteo_success(monkeypatch):
    monkeypatch.delenv("OPENWEATHER_API_KEY", raising=False)
    monkeypatch.setenv("ENABLE_LIVE_WEATHER", "true")

    geo_mock = MagicMock()
    geo_mock.raise_for_status.return_value = None
    geo_mock.json.return_value = {
        "results": [{"name": "Srinagar", "admin1": "Jammu and Kashmir", "country": "India", "latitude": 34.08, "longitude": 74.79}]
    }

    wx_mock = MagicMock()
    wx_mock.raise_for_status.return_value = None
    wx_mock.json.return_value = {
        "current": {
            "temperature_2m": -2.5,
            "apparent_temperature": -6.0,
            "relative_humidity_2m": 78,
            "wind_speed_10m": 11.2,
            "weather_code": 71,
        }
    }

    with patch("recommendations.requests.get", side_effect=[geo_mock, wx_mock]):
        res = recommendations.fetch_verified_weather("Srinagar")

    assert res["available"] is True
    assert res["source"] == "Open-Meteo API"
    assert res["temperature_c"] == -2.5
    assert res["condition"] == "Light snow"


# ---------------------------------------------------------------------------
# Ask Raha Chatbot Tests
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "question,expected_snippet",
    [
        ("What should I wear in Kashmir in January?", "Kashmir"),
        ("How many thermal sets should I pack for five days?", "thermal sets"),
        ("Is fleece enough for extreme cold?", "NOT enough"),
        ("How do I protect myself from freezing temperatures?", "extremities"),
        ("Which shoes are suitable for snow?", "waterproof"),
        ("How should I layer my clothes?", "Three-Layer"),
        ("What should I eat during cold weather?", "soups"),
        ("What precautions should first-time snow travellers take?", "penguin"),
        ("What should I do if I feel excessively cold?", "emergency"),
        ("What essentials should I carry?", "thermos"),
    ],
)
def test_ask_raha_fallback_answers_all_core_questions(question, expected_snippet):
    res = chatbot.ask_raha(question, prefer_bedrock=False)
    assert res["source"] == "local_fallback"
    assert "Not Generative AI" in res["source_label"]
    assert expected_snippet.lower() in res["reply"].lower()
    assert len(res["follow_ups"]) >= 1


def test_ask_raha_unrelated_and_medical_guardrails():
    unrelated = chatbot.ask_raha("Can you predict tomorrow's stock market prices?", prefer_bedrock=False)
    assert "don't have verified information" in unrelated["reply"].lower()

    medical = chatbot.ask_raha("Please diagnose my fever and prescribe a tablet.", prefer_bedrock=False)
    assert "cannot diagnose" in medical["reply"].lower()

    live_wx = chatbot.ask_raha("What is the live weather today in Leh?", prefer_bedrock=False)
    assert "cannot fetch live weather" in live_wx["reply"].lower()


def test_ask_raha_uses_bedrock_when_available():
    with patch("chatbot.invoke_bedrock_chat") as mock_bedrock:
        mock_bedrock.return_value = {
            "ok": True,
            "text": "Pack merino thermals and a windproof parka.",
            "model_id": "amazon.nova-lite-v1:0",
            "error": "",
        }
        res = chatbot.ask_raha(
            "What should I pack for Ladakh?",
            trip_context={"destination": "Ladakh", "month": "January", "trip_days": 5, "cold_tolerance": "Low", "activities": ["Sightseeing"]},
            prefer_bedrock=True,
        )
    assert res["source"] == "aws_bedrock"
    assert "Amazon Bedrock" in res["source_label"]
    assert "merino" in res["reply"].lower()


def test_ask_raha_falls_back_cleanly_on_bedrock_error():
    with patch("chatbot.invoke_bedrock_chat") as mock_bedrock:
        mock_bedrock.return_value = {
            "ok": False,
            "text": "",
            "model_id": "amazon.nova-lite-v1:0",
            "error": "AccessDeniedException",
        }
        res = chatbot.ask_raha("How should I layer my clothes?", prefer_bedrock=True)
    assert res["source"] == "local_fallback"
    assert res["error_note"] == "AccessDeniedException"
    assert "Three-Layer" in res["reply"]


# ---------------------------------------------------------------------------
# Food Near Me Tests
# ---------------------------------------------------------------------------
def test_food_general_suggestions_dietary_and_keyword_filters():
    veg = food_recommendations.get_general_food_suggestions(destination="Kashmir", dietary="Vegetarian")
    assert len(veg) > 0
    assert all(item["dietary"] == "Vegetarian" for item in veg)
    # Kahwa should rank near top for Kashmir
    assert any("Kahwa" in item["name"] for item in veg[:4])

    non_veg = food_recommendations.get_general_food_suggestions(dietary="Non-Vegetarian")
    assert len(non_veg) > 0
    assert all(item["dietary"] == "Non-Vegetarian" for item in non_veg)

    vegan_soup = food_recommendations.get_general_food_suggestions(dietary="Vegan", search_query="soup")
    assert len(vegan_soup) > 0
    assert all(item["vegan"] is True for item in vegan_soup)


def test_food_search_requires_explicit_consent():
    res = food_recommendations.search_nearby_restaurants("Srinagar", consent_granted=False)
    assert res["available"] is False
    assert res["source"] == "consent_required"
    assert res["places"] == []


def test_food_search_mocked_geoapify_no_invented_fields(monkeypatch):
    monkeypatch.setenv("GEOAPIFY_API_KEY", "test-key-not-real")
    monkeypatch.setenv("ENABLE_LIVE_PLACES", "true")

    geo_resp = MagicMock()
    geo_resp.raise_for_status.return_value = None
    geo_resp.json.return_value = {
        "features": [{"properties": {"lon": 74.8, "lat": 34.08, "formatted": "Srinagar, India"}}]
    }

    places_resp = MagicMock()
    places_resp.raise_for_status.return_value = None
    places_resp.json.return_value = {
        "features": [
            {
                "properties": {
                    "name": "Verified Test Cafe",
                    "formatted": "Residency Road, Srinagar",
                    "lat": 34.081,
                    "lon": 74.801,
                    "catering": {"cuisine": ["indian", "cafe"]},
                    "website": "https://example.org",
                }
            }
        ]
    }

    with patch("food_recommendations.requests.get", side_effect=[geo_resp, places_resp]):
        res = food_recommendations.search_nearby_restaurants("Srinagar", consent_granted=True, dietary="All")

    assert res["available"] is True
    assert len(res["places"]) == 1
    assert res["places"][0]["name"] == "Verified Test Cafe"
    assert "rating" not in res["places"][0]
    assert "price" not in res["places"][0]


def test_food_search_offline_osm_graceful_fallback(monkeypatch):
    monkeypatch.delenv("GEOAPIFY_API_KEY", raising=False)
    monkeypatch.setenv("ENABLE_LIVE_PLACES", "true")

    with patch("food_recommendations.requests.get", side_effect=food_recommendations.requests.ConnectionError("offline")):
        res = food_recommendations.search_nearby_restaurants("Manali", consent_granted=True)
    assert res["available"] is False
    assert res["places"] == []
    assert "unreachable" in res["message"].lower()


# ---------------------------------------------------------------------------
# AWS Integration & Lambda Tests
# ---------------------------------------------------------------------------
def test_aws_verify_identity_no_credentials():
    with patch("aws_integration.boto3.client") as mock_client:
        mock_client.return_value.get_caller_identity.side_effect = aws_integration.NoCredentialsError()
        status = aws_integration.verify_aws_identity()
    assert status["connected"] is False
    assert "Not Configured" in status["status_label"]


def test_aws_verify_identity_mocked_success():
    with patch("aws_integration.boto3.client") as mock_client:
        mock_client.return_value.get_caller_identity.return_value = {
            "Account": "123456789012",
            "Arn": "arn:aws:iam::123456789012:user/raha-dev",
        }
        status = aws_integration.verify_aws_identity()
    assert status["connected"] is True
    assert status["account_hint"] == "****9012"
    assert "123456789012" not in status["message"]


def test_aws_s3_upload_mocked_success(monkeypatch):
    monkeypatch.setenv("AWS_S3_BUCKET", "my-private-raha-bucket")
    with patch("aws_integration.boto3.client") as mock_client:
        mock_client.return_value.put_object.return_value = {}
        res = aws_integration.upload_checklist_to_s3("# Checklist", "Kashmir Valley")
    assert res["ok"] is True
    assert res["bucket"] == "my-private-raha-bucket"
    _, kwargs = mock_client.return_value.put_object.call_args
    assert kwargs["ServerSideEncryption"] == "AES256"


def test_lambda_handler_valid_and_invalid_requests():
    good_event = {
        "body": json.dumps({
            "destination": "Manali",
            "month": "December",
            "trip_days": 4,
            "cold_tolerance": "Low",
            "activities": ["Sightseeing", "Snow Activities"],
        })
    }
    resp = lambda_handler.lambda_handler(good_event)
    assert resp["statusCode"] == 200
    body = json.loads(resp["body"])
    assert body["ok"] is True
    assert body["plan"]["destination"] == "Manali"

    bad_resp = lambda_handler.lambda_handler({"body": json.dumps({"destination": "", "month": "January"})})
    assert bad_resp["statusCode"] == 400


# ---------------------------------------------------------------------------
# Streamlit AppTest Smoke Test across ALL 9 pages
# ---------------------------------------------------------------------------
def test_streamlit_all_nine_pages_render_without_exception():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20)
    at.run()
    assert not at.exception, f"Home Dashboard raised exception: {at.exception}"

    options = list(at.sidebar.radio[0].options)
    assert len(options) == 9
    for section in options:
        page_test = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20)
        page_test.session_state["nav_section"] = section
        page_test.run()
        assert not page_test.exception, f"Section '{section}' raised exception: {page_test.exception}"


def test_streamlit_checklist_select_all_and_reset_sync():
    from streamlit.testing.v1 import AppTest

    chk_at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20)
    chk_at.session_state["nav_section"] = "✅ Winter Packing Checklist"
    chk_at.run()
    total_cb = len(chk_at.checkbox)
    assert total_cb > 0

    [b for b in chk_at.button if b.label == "Select All"][0].click().run()
    assert sum(1 for cb in chk_at.checkbox if cb.value) == total_cb
    assert not chk_at.exception

    [b for b in chk_at.button if b.label == "Reset Checks"][0].click().run()
    assert sum(1 for cb in chk_at.checkbox if cb.value) == 0
    assert not chk_at.exception


def test_streamlit_home_form_updates_and_escapes_xss():
    from streamlit.testing.v1 import AppTest

    xss_at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    xss_at.text_input[0].set_value("<script>alert(1)</script>Leh")
    xss_at.button[0].click().run()
    raw_md = " ".join(m.value for m in xss_at.markdown)
    assert "<script>alert(1)</script>" not in raw_md
    assert "&lt;script&gt;alert(1)&lt;/script&gt;Leh" in raw_md
    assert not xss_at.exception
