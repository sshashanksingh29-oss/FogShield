"""Unit tests for Open-Meteo client, caching, horizon checks, and stale fallback."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx
import respx

from src.engine.weather_client import OpenMeteoClient, extract_snapshot_for_time
from src.providers.dynamo_repo import LocalWeatherCache


def _sample_hourly(base_dt: datetime, visibility: float = 180.0) -> dict:
    times = [(base_dt + timedelta(hours=i)).strftime("%Y-%m-%dT%H:00") for i in range(-2, 7)]
    return {
        "time": times,
        "visibility": [visibility] * len(times),
        "temperature_2m": [8.0] * len(times),
        "dew_point_2m": [7.5] * len(times),
        "relative_humidity_2m": [96.0] * len(times),
        "wind_speed_10m": [4.0] * len(times),
        "precipitation": [0.0] * len(times),
        "weather_code": [45] * len(times),
    }


def test_out_of_range_date_returns_explicit_status():
    client = OpenMeteoClient(cache=LocalWeatherCache())
    far_future = datetime.now(timezone.utc) + timedelta(days=25)
    res = client.fetch_hourly_series([(28.6, 77.2)], far_future, far_future + timedelta(hours=3))
    assert res[0]["data_status"] == "OUT_OF_RANGE"


def test_batched_fetch_caches_and_falls_back_to_stale_on_error():
    cache = LocalWeatherCache()
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    client = OpenMeteoClient(cache=cache)

    with respx.mock(assert_all_called=True) as mock:
        mock.get("https://api.open-meteo.com/v1/forecast").mock(
            return_value=httpx.Response(
                200,
                json=[
                    {"hourly": _sample_hourly(now, 150.0)},
                    {"hourly": _sample_hourly(now, 900.0)},
                ],
            )
        )
        live = client.fetch_hourly_series(
            [(28.61, 77.21), (27.18, 78.01)], now, now + timedelta(hours=3)
        )
    assert live[0]["data_status"] == "LIVE"
    assert live[1]["data_status"] == "LIVE"

    # Second call hits fresh cache without HTTP
    cached = client.fetch_hourly_series(
        [(28.61, 77.21), (27.18, 78.01)], now, now + timedelta(hours=3)
    )
    assert cached[0]["data_status"] == "CACHED"

    # Expire TTL so it attempts HTTP, fails, and falls back to STALE_CACHE
    for key in list(cache._store.keys()):
        cache._store[key]["ttlEpoch"] = 0

    with respx.mock() as mock:
        mock.get("https://api.open-meteo.com/v1/forecast").mock(
            side_effect=httpx.ConnectTimeout("timeout")
        )
        stale = client.fetch_hourly_series(
            [(28.61, 77.21), (27.18, 78.01)], now, now + timedelta(hours=3)
        )
    assert stale[0]["data_status"] == "STALE_CACHE"
    snap = extract_snapshot_for_time(stale[0]["hourly"], now, stale[0]["data_status"], stale[0]["fetched_at_iso"])
    assert snap.visibility_m == 150.0
