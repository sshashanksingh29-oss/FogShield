"""Integration tests for Lambda handlers (analyze_route, journeys, hazards, alerts)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import httpx
import respx

from src.handlers import alert_scheduler, analyze_route, geocode_search, hazards, journeys, preferences


def _mock_open_meteo_response(base_dt: datetime, visibility: float = 140.0):
    times = [(base_dt + timedelta(hours=i)).strftime("%Y-%m-%dT%H:00") for i in range(-3, 12)]
    hourly = {
        "time": times,
        "visibility": [visibility] * len(times),
        "temperature_2m": [7.0] * len(times),
        "dew_point_2m": [6.8] * len(times),
        "relative_humidity_2m": [96.0] * len(times),
        "wind_speed_10m": [3.0] * len(times),
        "precipitation": [0.0] * len(times),
        "weather_code": [45] * len(times),
    }
    return [{"hourly": hourly}] * 20


def test_geocode_search_returns_mock_places():
    res = geocode_search.lambda_handler({"queryStringParameters": {"q": "Agra"}})
    assert res["statusCode"] == 200
    body = json.loads(res["body"])
    assert any("Agra" in p["label"] for p in body["places"])


def test_analyze_route_handler_end_to_end():
    dep = datetime.now(timezone.utc) + timedelta(hours=1)
    event = {
        "body": json.dumps(
            {
                "origin": {"label": "New Delhi, Delhi", "lat": 28.6139, "lng": 77.2090},
                "destination": {"label": "Agra, Uttar Pradesh", "lat": 27.1767, "lng": 78.0081},
                "departureIso": dep.isoformat(),
                "includeAlternatives": True,
            }
        )
    }
    with respx.mock() as mock:
        mock.get("https://api.open-meteo.com/v1/forecast").mock(
            return_value=httpx.Response(200, json=_mock_open_meteo_response(dep, 160.0))
        )
        res = analyze_route.lambda_handler(event)

    assert res["statusCode"] == 200
    body = json.loads(res["body"])
    assert len(body["routes"]) == 2
    assert body["routes"][0]["summary"]["band"] == "SEVERE"
    assert "disclaimer" in body


def test_journeys_crud_and_alert_scheduler():
    dep = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    create_res = journeys.lambda_handler(
        {
            "httpMethod": "POST",
            "headers": {"x-demo-user-id": "u-test"},
            "body": json.dumps(
                {
                    "origin": {"label": "New Delhi, Delhi", "lat": 28.6139, "lng": 77.2090},
                    "destination": {"label": "Agra, Uttar Pradesh", "lat": 27.1767, "lng": 78.0081},
                    "departureIso": dep,
                    "alertsEnabled": True,
                    "latestRiskScore": 82,
                    "latestRiskBand": "SEVERE",
                }
            ),
        }
    )
    assert create_res["statusCode"] == 201
    created = json.loads(create_res["body"])["journey"]

    # Run scheduler -> should detect 1 upcoming journey and trigger alert once
    with respx.mock() as mock:
        mock.get("https://api.open-meteo.com/v1/forecast").mock(
            return_value=httpx.Response(
                200, json=_mock_open_meteo_response(datetime.now(timezone.utc), 120.0)
            )
        )
        sched_1 = alert_scheduler.lambda_handler({})
        sched_2 = alert_scheduler.lambda_handler({})
    assert sched_1 == {"checked": 1, "alertsSent": 1}
    assert sched_2 == {"checked": 1, "alertsSent": 0}  # Deduplicated

    del_res = journeys.lambda_handler(
        {
            "httpMethod": "DELETE",
            "headers": {"x-demo-user-id": "u-test"},
            "pathParameters": {"journeyId": created["journeyId"]},
        }
    )
    assert del_res["statusCode"] == 200


def test_hazards_upload_url_and_preferences():
    url_res = hazards.lambda_handler(
        {
            "httpMethod": "POST",
            "path": "/api/hazards/upload-url",
            "headers": {"x-demo-user-id": "u-test"},
            "body": json.dumps({"contentType": "image/jpeg", "sizeBytes": 102400}),
        }
    )
    assert url_res["statusCode"] == 200
    assert "uploadUrl" in json.loads(url_res["body"])

    create_hz = hazards.lambda_handler(
        {
            "httpMethod": "POST",
            "path": "/api/hazards",
            "headers": {"x-demo-user-id": "u-test"},
            "body": json.dumps(
                {
                    "lat": 28.5,
                    "lng": 77.4,
                    "hazardType": "DENSE_FOG",
                    "severity": "HIGH",
                    "description": "Zero visibility near toll plaza.",
                }
            ),
        }
    )
    assert create_hz["statusCode"] == 201

    pref_res = preferences.lambda_handler(
        {
            "httpMethod": "PUT",
            "headers": {"x-demo-user-id": "u-test"},
            "body": json.dumps({"preferredLanguage": "hi", "theme": "dark", "alertsOptIn": True}),
        }
    )
    assert pref_res["statusCode"] == 200
    prefs = json.loads(pref_res["body"])["preferences"]
    assert prefs["preferredLanguage"] == "hi"
    assert prefs["theme"] == "dark"
