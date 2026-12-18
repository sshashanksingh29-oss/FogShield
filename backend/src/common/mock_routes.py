"""Clearly labelled mock locations and winter fog corridors for local development.

NOTE: These routes are deterministic local development fixtures used when
FOGSHIELD_ENV=local instead of live Amazon Location Service API calls.
Real weather forecasts are still fetched from Open-Meteo (with stale-cache fallback).
"""

from __future__ import annotations

import math
from typing import Any

MOCK_PLACES: list[dict[str, Any]] = [
    {"placeId": "mock-del", "label": "New Delhi, Delhi", "lat": 28.6139, "lng": 77.2090},
    {"placeId": "mock-noi", "label": "Noida, Uttar Pradesh", "lat": 28.5355, "lng": 77.3910},
    {"placeId": "mock-agr", "label": "Agra, Uttar Pradesh", "lat": 27.1767, "lng": 78.0081},
    {"placeId": "mock-mtr", "label": "Mathura, Uttar Pradesh", "lat": 27.4924, "lng": 77.6737},
    {"placeId": "mock-chd", "label": "Chandigarh, Chandigarh", "lat": 30.7333, "lng": 76.7794},
    {"placeId": "mock-amb", "label": "Ambala, Haryana", "lat": 30.3782, "lng": 76.7767},
    {"placeId": "mock-knl", "label": "Karnal, Haryana", "lat": 29.6857, "lng": 76.9905},
    {"placeId": "mock-pnp", "label": "Panipat, Haryana", "lat": 29.3909, "lng": 76.9635},
    {"placeId": "mock-lko", "label": "Lucknow, Uttar Pradesh", "lat": 26.8467, "lng": 80.9462},
    {"placeId": "mock-knp", "label": "Kanpur, Uttar Pradesh", "lat": 26.4499, "lng": 80.3319},
    {"placeId": "mock-vns", "label": "Varanasi, Uttar Pradesh", "lat": 25.3176, "lng": 82.9739},
    {"placeId": "mock-pry", "label": "Prayagraj, Uttar Pradesh", "lat": 25.4358, "lng": 81.8463},
    {"placeId": "mock-gkp", "label": "Gorakhpur, Uttar Pradesh", "lat": 26.7606, "lng": 83.3732},
    {"placeId": "mock-jpr", "label": "Jaipur, Rajasthan", "lat": 26.9124, "lng": 75.7873},
    {"placeId": "mock-ggn", "label": "Gurugram, Haryana", "lat": 28.4595, "lng": 77.0266},
    {"placeId": "mock-mrt", "label": "Meerut, Uttar Pradesh", "lat": 28.9845, "lng": 77.7064},
    {"placeId": "mock-har", "label": "Haridwar, Uttarakhand", "lat": 29.9457, "lng": 78.1642},
]

# Waypoints formatted as (lat, lng)
_CORRIDOR_LIBRARY: dict[tuple[str, str], list[dict[str, Any]]] = {
    ("New Delhi", "Agra"): [
        {
            "routeId": "mock-del-agr-yamuna",
            "name": "Yamuna Expressway (Primary)",
            "isPrimary": True,
            "isMockRoute": True,
            "distanceKm": 233.0,
            "durationMinutes": 215.0,
            "waypoints": [
                (28.6139, 77.2090),
                (28.5355, 77.3910),
                (28.3520, 77.5290),
                (28.0550, 77.6100),
                (27.7850, 77.6850),
                (27.4924, 77.7450),
                (27.2950, 77.9100),
                (27.1767, 78.0081),
            ],
        },
        {
            "routeId": "mock-del-agr-nh19",
            "name": "NH-19 via Faridabad & Mathura (Alternative)",
            "isPrimary": False,
            "isMockRoute": True,
            "distanceKm": 214.0,
            "durationMinutes": 255.0,
            "waypoints": [
                (28.6139, 77.2090),
                (28.4089, 77.3178),
                (28.1473, 77.3260),
                (27.8550, 77.4500),
                (27.4924, 77.6737),
                (27.3200, 77.8100),
                (27.1767, 78.0081),
            ],
        },
    ],
    ("New Delhi", "Chandigarh"): [
        {
            "routeId": "mock-del-chd-nh44",
            "name": "NH-44 via Panipat & Ambala (Primary)",
            "isPrimary": True,
            "isMockRoute": True,
            "distanceKm": 248.0,
            "durationMinutes": 260.0,
            "waypoints": [
                (28.6139, 77.2090),
                (28.9931, 77.0151),
                (29.3909, 76.9635),
                (29.6857, 76.9905),
                (29.9695, 76.8783),
                (30.3782, 76.7767),
                (30.5800, 76.8100),
                (30.7333, 76.7794),
            ],
        },
        {
            "routeId": "mock-del-chd-nh152d",
            "name": "Trans-Haryana NH-152D Corridor (Alternative)",
            "isPrimary": False,
            "isMockRoute": True,
            "distanceKm": 266.0,
            "durationMinutes": 245.0,
            "waypoints": [
                (28.6139, 77.2090),
                (28.8955, 76.6066),
                (29.3100, 76.4800),
                (29.8040, 76.4030),
                (30.2100, 76.5400),
                (30.4800, 76.6800),
                (30.7333, 76.7794),
            ],
        },
    ],
    ("Lucknow", "Kanpur"): [
        {
            "routeId": "mock-lko-knp-nh27",
            "name": "NH-27 via Unnao (Primary)",
            "isPrimary": True,
            "isMockRoute": True,
            "distanceKm": 91.0,
            "durationMinutes": 115.0,
            "waypoints": [
                (26.8467, 80.9462),
                (26.7400, 80.8050),
                (26.6450, 80.6400),
                (26.5490, 80.4878),
                (26.4499, 80.3319),
            ],
        },
        {
            "routeId": "mock-lko-knp-outer",
            "name": "Outer Ring & Bithoor Link (Alternative)",
            "isPrimary": False,
            "isMockRoute": True,
            "distanceKm": 106.0,
            "durationMinutes": 135.0,
            "waypoints": [
                (26.8467, 80.9462),
                (26.8100, 80.7200),
                (26.7100, 80.5200),
                (26.6120, 80.2700),
                (26.4499, 80.3319),
            ],
        },
    ],
    ("New Delhi", "Jaipur"): [
        {
            "routeId": "mock-del-jpr-nh48",
            "name": "NH-48 via Gurugram & Behror (Primary)",
            "isPrimary": True,
            "isMockRoute": True,
            "distanceKm": 272.0,
            "durationMinutes": 290.0,
            "waypoints": [
                (28.6139, 77.2090),
                (28.4595, 77.0266),
                (28.1920, 76.6191),
                (27.8890, 76.2800),
                (27.4900, 76.0200),
                (27.1800, 75.8900),
                (26.9124, 75.7873),
            ],
        },
        {
            "routeId": "mock-del-jpr-ne4",
            "name": "Delhi-Mumbai Expressway NE-4 Link (Alternative)",
            "isPrimary": False,
            "isMockRoute": True,
            "distanceKm": 286.0,
            "durationMinutes": 240.0,
            "waypoints": [
                (28.6139, 77.2090),
                (28.2500, 77.0700),
                (27.9500, 76.9500),
                (27.5600, 76.6200),
                (27.1800, 76.3400),
                (26.9124, 75.7873),
            ],
        },
    ],
}


def _approx_distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _match_corridor_key(origin_label: str, dest_label: str) -> tuple[list[dict[str, Any]], bool]:
    o_low = origin_label.lower()
    d_low = dest_label.lower()
    for (city_a, city_b), routes in _CORRIDOR_LIBRARY.items():
        if city_a.lower() in o_low and city_b.lower() in d_low:
            return routes, False
        if city_b.lower() in o_low and city_a.lower() in d_low:
            return routes, True
    return [], False


def get_mock_routes(
    origin: dict[str, Any],
    destination: dict[str, Any],
    include_alternatives: bool = True,
) -> list[dict[str, Any]]:
    """Return primary and optional alternative mock routes for local development."""
    matched, reversed_dir = _match_corridor_key(
        origin.get("label", ""), destination.get("label", "")
    )
    if matched:
        results = []
        for idx, route in enumerate(matched):
            if not include_alternatives and idx > 0:
                continue
            pts = list(reversed(route["waypoints"])) if reversed_dir else list(route["waypoints"])
            results.append(
                {
                    "routeId": route["routeId"],
                    "name": route["name"],
                    "isPrimary": route["isPrimary"],
                    "isMockRoute": True,
                    "distanceKm": route["distanceKm"],
                    "durationMinutes": route["durationMinutes"],
                    "coordinates": pts,
                }
            )
        return results

    # Dynamic curved interpolation fallback for any custom origin/destination pair
    lat1, lng1 = float(origin["lat"]), float(origin["lng"])
    lat2, lng2 = float(destination["lat"]), float(destination["lng"])
    straight_km = max(10.0, _approx_distance_km(lat1, lng1, lat2, lng2))
    road_km = round(straight_km * 1.18, 1)
    duration_min = round((road_km / 52.0) * 60.0, 1)

    def build_curve(offset_factor: float) -> list[tuple[float, float]]:
        steps = 7
        coords: list[tuple[float, float]] = []
        d_lat = lat2 - lat1
        d_lng = lng2 - lng1
        for i in range(steps + 1):
            t = i / steps
            bend = math.sin(t * math.pi) * offset_factor
            coords.append((round(lat1 + d_lat * t - d_lng * bend, 5), round(lng1 + d_lng * t + d_lat * bend, 5)))
        return coords

    routes = [
        {
            "routeId": "mock-custom-primary",
            "name": "Primary Highway Corridor (Local Mock)",
            "isPrimary": True,
            "isMockRoute": True,
            "distanceKm": road_km,
            "durationMinutes": duration_min,
            "coordinates": build_curve(0.04),
        }
    ]
    if include_alternatives:
        alt_km = round(road_km * 1.09, 1)
        routes.append(
            {
                "routeId": "mock-custom-alt",
                "name": "Secondary Bypass Route (Local Mock)",
                "isPrimary": False,
                "isMockRoute": True,
                "distanceKm": alt_km,
                "durationMinutes": round((alt_km / 55.0) * 60.0, 1),
                "coordinates": build_curve(-0.07),
            }
        )
    return routes
