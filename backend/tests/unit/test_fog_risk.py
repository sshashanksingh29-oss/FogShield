"""Unit tests for rule-based Fog Risk Index, missing visibility, and departure windows."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx
import respx

from src.engine.fog_risk import (
    SAFETY_DISCLAIMER,
    analyze_routes,
    classify_risk_band,
    compute_point_risk,
    score_visibility,
)
from src.engine.weather_client import OpenMeteoClient, WeatherSnapshot
from src.providers.dynamo_repo import LocalWeatherCache


def test_visibility_scoring_bands():
    assert score_visibility(40.0)[0] == 100.0
    assert 75.0 <= score_visibility(180.0)[0] < 100.0
    assert 50.0 <= score_visibility(350.0)[0] < 75.0
    assert 25.0 <= score_visibility(750.0)[0] < 50.0
    assert score_visibility(3500.0)[0] == 0.0
    assert classify_risk_band(80)["band"] == "SEVERE"
    assert classify_risk_band(55)["band"] == "HIGH"
    assert classify_risk_band(30)["band"] == "MODERATE"
    assert classify_risk_band(10)["band"] == "LOW"


def test_missing_visibility_is_estimated_and_flagged():
    snap = WeatherSnapshot(
        visibility_m=None,
        temperature_c=7.0,
        dew_point_c=6.8,
        humidity_pct=97.0,
        wind_speed_kmh=3.0,
        precipitation_mm=0.0,
        weather_code=45,
        forecast_hour_iso="2026-12-18T02:00:00Z",
        data_status="LIVE",
        fetched_at_iso="2026-12-18T00:00:00Z",
    )
    risk = compute_point_risk(snap)
    assert risk["dataQuality"] == "ESTIMATED"
    assert risk["riskScore"] is not None
    assert risk["riskScore"] >= 60


def test_analyze_routes_recommends_better_later_departure():
    dep = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) + timedelta(hours=2)
    times = [(dep + timedelta(hours=i)).strftime("%Y-%m-%dT%H:00") for i in range(-2, 9)]
    # Dense fog at departure (idx 2 -> 120m), clearing 3h later (idx 5+ -> 2800m)
    vis = [120, 120, 120, 350, 900, 2800, 3500, 4000, 4000, 4000, 4000]
    wmo = [45, 45, 45, 45, 3, 1, 0, 0, 0, 0, 0]
    hourly = {
        "time": times,
        "visibility": vis,
        "temperature_2m": [7.0] * len(times),
        "dew_point_2m": [6.5, 6.5, 6.5, 6.0, 5.0, 3.0, 2.0, 2.0, 2.0, 2.0, 2.0],
        "relative_humidity_2m": [97, 97, 97, 92, 82, 65, 55, 50, 50, 50, 50],
        "wind_speed_10m": [3, 3, 3, 5, 8, 12, 14, 14, 14, 14, 14],
        "precipitation": [0.0] * len(times),
        "weather_code": wmo,
    }
    routes = [
        {
            "routeId": "test-route",
            "name": "Test Corridor",
            "isPrimary": True,
            "isMockRoute": True,
            "distanceKm": 80.0,
            "durationMinutes": 90.0,
            "coordinates": [(28.61, 77.21), (28.10, 77.50), (27.60, 77.80)],
        }
    ]

    with respx.mock() as mock:
        mock.get("https://api.open-meteo.com/v1/forecast").mock(
            return_value=httpx.Response(200, json=[{"hourly": hourly}] * 11)
        )
        result = analyze_routes(
            routes=routes,
            departure_dt=dep,
            weather_client=OpenMeteoClient(cache=LocalWeatherCache()),
        )

    assert result["disclaimer"] == SAFETY_DISCLAIMER
    assert result["routes"][0]["summary"]["band"] == "SEVERE"
    assert result["recommendedDeparture"] is not None
    assert result["recommendedDeparture"]["offsetHours"] >= 3
    assert result["recommendedDeparture"]["peakRiskScore"] < result["routes"][0]["summary"]["peakRiskScore"]


def test_previously_tied_points_can_have_different_local_scores():
    def score(h,spread,wind):
        return compute_point_risk(WeatherSnapshot(
            visibility_m=5000, temperature_c=10, dew_point_c=10-spread,
            humidity_pct=h,wind_speed_kmh=wind,precipitation_mm=0,
            weather_code=0,forecast_hour_iso="2026-12-18T00:00:00Z",
            data_status="LIVE",fetched_at_iso="2026-12-17T22:00:00Z"))
    a,b,c = score(81,3.1,11),score(85,2.75,9),score(88,2.1,7)
    assert a["riskScore"] < b["riskScore"] < c["riskScore"] < 25
    assert b["components"]["persistenceScore"] == 42
    assert score(85,2.75,9)==b
    assert score(85,2.75,8)["riskScore"] > b["riskScore"]
