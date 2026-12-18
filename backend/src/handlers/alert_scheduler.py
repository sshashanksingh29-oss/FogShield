"""Scheduled EventBridge Lambda handler for automated fog email alerts."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from dateutil import parser as date_parser

from src.engine.fog_risk import SAFETY_DISCLAIMER, analyze_routes
from src.engine.weather_client import OpenMeteoClient
from src.providers.dynamo_repo import get_repository, get_weather_cache
from src.providers.geo_provider import get_geo_provider
from src.providers.storage_alerts import get_storage_alert_service

THRESHOLD_ORDER = {"LOW": 0, "MODERATE": 1, "HIGH": 2, "SEVERE": 3}


def lambda_handler(
    event: dict[str, Any],
    context: Any = None,
    weather_client: OpenMeteoClient | None = None,
) -> dict[str, Any]:
    """Check upcoming monitored journeys and send SNS fog advisories if threshold met."""
    repo = get_repository()
    geo = get_geo_provider()
    alerts = get_storage_alert_service()
    client = weather_client or OpenMeteoClient(cache=get_weather_cache())

    now_epoch = int(time.time())
    horizon_epoch = now_epoch + 6 * 3600  # Next 6 hours
    journeys = repo.list_active_alert_journeys(max_epoch=horizon_epoch)

    checked = 0
    sent = 0
    for journey in journeys:
        checked += 1
        last_sent = int(journey.get("lastAlertSentAt", 0))
        if now_epoch - last_sent < 7200:  # Deduplicate within 2 hours
            continue

        user_prefs = repo.get_preferences(journey["userId"], "")
        threshold_band = str(user_prefs.get("riskThreshold", "HIGH"))
        dep_dt = date_parser.isoparse(journey["departureIso"]).astimezone(timezone.utc)

        routes = geo.calculate_routes(
            origin=journey["origin"],
            destination=journey["destination"],
            include_alternatives=False,
        )
        analysis = analyze_routes(
            routes=routes,
            departure_dt=dep_dt,
            weather_client=client,
            departure_offsets=(0, 1, 2),
        )
        primary = analysis["routes"][0]
        summary = primary["summary"]
        band = summary["band"]

        if THRESHOLD_ORDER.get(band, -1) >= THRESHOLD_ORDER.get(threshold_band, 2):
            rec = analysis.get("recommendedDeparture")
            rec_line = ""
            if rec and rec.get("offsetHours", 0) != 0 and rec.get("peakRiskScore") is not None:
                rec_line = (
                    f"\nBetter departure option: {rec['departureIso']} "
                    f"(Peak risk {rec['peakRiskScore']}/100, min visibility {rec['minVisibilityMeters']} m)."
                )
            msg = (
                f"FogShield Advisory for {journey.get('routeLabel')}\n"
                f"Departure: {journey['departureIso']}\n"
                f"Fog Risk Band: {band} ({summary['peakRiskScore']}/100)\n"
                f"Minimum Forecast Visibility: {summary['minVisibilityMeters']} m"
                f"{rec_line}\n\n{SAFETY_DISCLAIMER}"
            )
            alerts.publish_fog_alert(
                subject=f"FogShield {band} Fog Alert: {journey.get('routeLabel')}",
                message=msg,
            )
            repo.update_journey(
                journey["userId"],
                journey["journeyId"],
                {
                    "latestRiskScore": summary["peakRiskScore"],
                    "latestRiskBand": band,
                    "lastAlertSentAt": now_epoch,
                },
            )
            sent += 1

    return {"checked": checked, "alertsSent": sent}
