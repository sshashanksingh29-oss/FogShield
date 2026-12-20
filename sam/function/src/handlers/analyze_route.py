"""Lambda handler for POST /api/routes/analyze."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from dateutil import parser as date_parser

from src.common.response import api_response, parse_json_body
from src.engine.fog_risk import analyze_routes
from src.engine.weather_client import MetNoClient, OpenMeteoClient
from src.providers.dynamo_repo import get_repository, get_weather_cache
from src.providers.geo_provider import get_geo_provider
from src.providers.warning_provider import SachetCapWarningProvider

_SHARED_WARNING_PROVIDER = SachetCapWarningProvider()


def _parse_departure(raw_iso: str | None) -> datetime:
    if not raw_iso:
        return datetime.now(timezone.utc)
    dt = date_parser.isoparse(raw_iso)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _validate_point(point: Any, name: str) -> dict[str, Any]:
    if not isinstance(point, dict) or "lat" not in point or "lng" not in point:
        raise ValueError(f"'{name}' must include 'lat' and 'lng'.")
    lat = float(point["lat"])
    lng = float(point["lng"])
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        raise ValueError(f"'{name}' coordinates are out of bounds.")
    return {
        "label": str(point.get("label", f"{lat:.3f}, {lng:.3f}")),
        "lat": lat,
        "lng": lng,
    }


def lambda_handler(
    event: dict[str, Any],
    context: Any = None,
    weather_client: OpenMeteoClient | None = None,
    warning_provider: SachetCapWarningProvider | None = None,
    met_no_client: MetNoClient | None = None,
) -> dict[str, Any]:
    """Calculate multi-source route fog risk, official warnings, and departure advice."""
    try:
        body = parse_json_body(event)
        if body.get("mode") == "train":
            from src.engine.rail import analyze_trains
            cache = get_weather_cache()
            return api_response(200, analyze_trains(
                body, weather_client or OpenMeteoClient(cache=cache),
                met_no_client or MetNoClient(cache=cache),
                warning_provider or _SHARED_WARNING_PROVIDER))
        origin = _validate_point(body.get("origin"), "origin")
        destination = _validate_point(body.get("destination"), "destination")
        if (origin["lat"], origin["lng"]) == (destination["lat"], destination["lng"]):
            raise ValueError("Choose two different locations.")
        departure_dt = _parse_departure(body.get("departureIso"))
        include_alternatives = bool(body.get("includeAlternatives", True))

        geo = get_geo_provider()
        routes = geo.calculate_routes(
            origin=origin,
            destination=destination,
            include_alternatives=include_alternatives,
        )

        phase=body.get("phase") if include_alternatives else None
        more=len(routes)>1
        if phase=="main":
            routes=routes[:1]
        elif phase=="other":
            if not more:
                return api_response(200,{"routes":[]})
            routes=routes[1:]

        # Fetch active community hazards inside route corridor bounding box first
        all_lats = [lat for r in routes for lat, _ in r["coordinates"]]
        all_lngs = [lng for r in routes for _, lng in r["coordinates"]]
        repo = get_repository()
        hazards = repo.list_hazards(
            min_lat=min(all_lats) - 0.15,
            max_lat=max(all_lats) + 0.15,
            min_lng=min(all_lngs) - 0.15,
            max_lng=max(all_lngs) + 0.15,
        )

        # Exclude explicit demo entries, including previously saved local test reports.
        hazards = [h for h in hazards if not h.get("isMockData") and not
                   str(h.get("description", "")).strip().upper().startswith(("TEST REPORT", "[TEST REPORT]"))]

        cache = get_weather_cache()
        client = weather_client or OpenMeteoClient(cache=cache)
        sec_client = met_no_client or MetNoClient(cache=cache)
        warn_prov = warning_provider or _SHARED_WARNING_PROVIDER

        analysis = analyze_routes(
            routes=routes,
            departure_dt=departure_dt,
            weather_client=client,
            origin_label=origin["label"],
            destination_label=destination["label"],
            warning_provider=warn_prov,
            met_no_client=sec_client,
            community_hazards=hazards,
        )

        return api_response(
            200,
            {
                "origin": origin,
                "destination": destination,
                "hazardsOnCorridor": hazards,
                "additionalRoutes": phase=="main" and more,
                **analysis,
            },
        )
    except ValueError as exc:
        return api_response(400, {"error": str(exc)})
    except Exception as exc:
        return api_response(500, {"error": f"Route analysis failed: {exc}"})
