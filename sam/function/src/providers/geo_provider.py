"""Geocoding and route calculation provider (Amazon Location Service + local mock)."""

from __future__ import annotations

from typing import Any

import boto3
import os
import httpx
import math

from src.common.config import get_settings
from src.common.mock_routes import MOCK_PLACES, get_mock_routes


class GeoProvider:
    """Interface for place search and route calculation."""

    def search_places(self, query: str, limit: int = 8) -> list[dict[str, Any]]:
        raise NotImplementedError

    def calculate_routes(
        self,
        origin: dict[str, Any],
        destination: dict[str, Any],
        include_alternatives: bool = True,
    ) -> list[dict[str, Any]]:
        raise NotImplementedError


class MockGeoProvider(GeoProvider):
    """Clearly labelled local mock provider using North Indian winter corridor fixtures."""

    def search_places(self, query: str, limit: int = 8) -> list[dict[str, Any]]:
        q = query.strip().lower()
        if not q:
            return [{**p, "isMockPlace": True} for p in MOCK_PLACES[:limit]]
        matches = [
            {**p, "isMockPlace": True}
            for p in MOCK_PLACES
            if q in p["label"].lower()
        ]
        return matches[:limit]

    def calculate_routes(
        self,
        origin: dict[str, Any],
        destination: dict[str, Any],
        include_alternatives: bool = True,
    ) -> list[dict[str, Any]]:
        return get_mock_routes(
            origin=origin,
            destination=destination,
            include_alternatives=include_alternatives,
        )


class RoadGeoProvider(MockGeoProvider):
    """Local place search with optional OSRM road directions."""

    def calculate_routes(self, origin, destination, include_alternatives=True):
        base = os.environ["FOGSHIELD_OSRM_URL"].rstrip("/")
        if not os.getenv("FOGSHIELD_SECOND_ROUTER"):
            return self._route(base, origin, destination, include_alternatives)
        import logging
        import time
        key = (origin["lat"], origin["lng"], destination["lat"], destination["lng"], include_alternatives)
        cache = type(self)._roads
        now = time.monotonic()
        if key in cache and cache[key][0] > now:
            return cache[key][1]
        if now < type(self)._retry:
            return self._preview(origin, destination)
        for url in (base, os.environ["FOGSHIELD_SECOND_ROUTER"]):
            try:
                if url != base:
                    delay = 1.1 - (time.monotonic() - getattr(type(self), "_last_backup", 0))
                    if delay > 0:
                        time.sleep(delay)
                    type(self)._last_backup = time.monotonic()
                result = self._route(url, origin, destination, include_alternatives)
                if len(cache) >= 8:
                    cache.pop(next(iter(cache)))
                cache[key] = (time.monotonic() + 1800, result)
                return result
            except ValueError as err:
                cause = err.__cause__
                status = getattr(getattr(cause, "response", None), "status_code", None)
                logging.warning("Routing %s failed: %s status=%s detail=%.180s",
                                httpx.URL(url).host, type(cause).__name__, status, str(cause))
        type(self)._retry = time.monotonic() + 60
        return self._preview(origin, destination)

    _roads = {}
    _retry = 0

    @staticmethod
    def _preview(origin, destination):
        # Never invent a road from a straight line or the generic curved fixture.
        from src.common.mock_routes import _match_corridor_key
        start, end = [p["label"].split(",")[0] for p in (origin, destination)]
        if {start, end} == {"New Delhi", "Kanpur"}:
            # Illustrative corridor via Agra, Etawah and Auraiya, not navigation.
            points = [(28.6139,77.209), (28.5355,77.391), (28.352,77.529),
                      (28.055,77.61), (27.785,77.685), (27.4924,77.745),
                      (27.1767,78.0081), (27.16,78.4), (27.10,78.59),
                      (26.78,79.02), (26.47,79.51), (26.37,79.95), (26.4499,80.3319)]
            return [dict(routeId="preview-delhi-kanpur", name="Demo via Agra and Etawah",
                         isPrimary=True, isMockRoute=True, distanceKm=515, durationMinutes=480,
                         coordinates=points if start=="New Delhi" else points[::-1])]
        if _match_corridor_key(start,end)[0]:
            return get_mock_routes(origin,destination,False)
        raise ValueError("Road service offline. No saved route for this pair. Try New Delhi to Kanpur for a demo.")

    def _route(self, base, origin, destination, include_alternatives):
        endpoints = ";".join(f"{float(p['lng']):.6f},{float(p['lat']):.6f}"
                             for p in (origin, destination))
        try:
            response = httpx.get(f"{base}/route/v1/driving/{endpoints}",
                params={"alternatives": str(include_alternatives).lower(),
                        "geometries": "geojson", "overview": "full", "annotations": "duration"},
                headers={"User-Agent": "FogShield/1.1 (+https://fogshield.onrender.com)"}, timeout=3 if os.getenv("FOGSHIELD_SECOND_ROUTER") else 15)
            response.raise_for_status()
            payload = response.json()
            if payload.get("code") != "Ok" or not payload.get("routes"):
                raise ValueError()
            routes = []
            for i, item in enumerate(payload["routes"][:2 if include_alternatives else 1]):
                coords = [(float(lat),float(lng)) for lng,lat in item["geometry"]["coordinates"]]
                if len(coords)<2 or any(not (-90<=a<=90 and -180<=b<=180) for a,b in coords):
                    raise ValueError()
                seconds = [float(t) for leg in item.get("legs", [])
                           for t in leg.get("annotation",{}).get("duration",[])]
                km, mins = float(item["distance"])/1000, float(item["duration"])/60
                if not (0 < km < math.inf and 0 < mins < math.inf):
                    raise ValueError()
                routes.append({"routeId": f"osrm-{i}", "name": "Driving route" if not i else "Alternative drive",
                    "isMockRoute": False, "isPrimary": i==0, "distanceKm": round(km,2),
                    "durationMinutes": mins, "coordinates": coords, "edgeSeconds": seconds})
            return routes
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ValueError("Road routing unavailable. Check your OSRM service or retry later.") from exc


class AmazonLocationGeoProvider(GeoProvider):
    """AWS Amazon Location Service integration for Place Index and Route Calculator."""

    def __init__(self) -> None:
        settings = get_settings()
        self.place_index = settings.location_place_index
        self.route_calculator = settings.location_route_calculator
        self.client = boto3.client("location", region_name=settings.aws_region)

    def search_places(self, query: str, limit: int = 8) -> list[dict[str, Any]]:
        if not query.strip():
            return []
        resp = self.client.search_place_index_for_text(
            IndexName=self.place_index,
            Text=query.strip(),
            MaxResults=limit,
        )
        results: list[dict[str, Any]] = []
        for item in resp.get("Results", []):
            place = item.get("Place", {})
            point = place.get("Geometry", {}).get("Point", [])
            if len(point) == 2:
                results.append(
                    {
                        "placeId": item.get("PlaceId", place.get("Label", "place")),
                        "label": place.get("Label", query),
                        "lat": point[1],
                        "lng": point[0],
                        "isMockPlace": False,
                    }
                )
        return results

    def calculate_routes(
        self,
        origin: dict[str, Any],
        destination: dict[str, Any],
        include_alternatives: bool = True,
    ) -> list[dict[str, Any]]:
        resp = self.client.calculate_route(
            CalculatorName=self.route_calculator,
            DeparturePosition=[float(origin["lng"]), float(origin["lat"])],
            DestinationPosition=[float(destination["lng"]), float(destination["lat"])],
            TravelMode="Car",
            IncludeLegGeometry=True,
            DistanceUnit="Kilometers",
        )
        summary = resp.get("Summary", {})
        coords: list[tuple[float, float]] = []
        for leg in resp.get("Legs", []):
            for pt in leg.get("Geometry", {}).get("LineString", []):
                coords.append((float(pt[1]), float(pt[0])))
        if len(coords) < 2:
            raise ValueError("Road geometry unavailable.")
        return [
            {
                "routeId": "aws-location-primary",
                "name": "Recommended Route (Amazon Location)",
                "isPrimary": True,
                "isMockRoute": False,
                "distanceKm": round(float(summary.get("Distance", 0.0)), 1),
                "durationMinutes": round(float(summary.get("DurationSeconds", 0.0)) / 60.0, 1),
                "coordinates": coords,
            }
        ]


def get_geo_provider() -> GeoProvider:
    if not get_settings().is_local:
        return AmazonLocationGeoProvider()
    if os.environ.get("FOGSHIELD_OSRM_URL"):
        return RoadGeoProvider()
    return MockGeoProvider()
