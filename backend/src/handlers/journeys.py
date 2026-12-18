"""Lambda handler for /api/journeys CRUD endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from dateutil import parser as date_parser

from src.common.auth import extract_user
from src.common.response import api_response, parse_json_body
from src.providers.dynamo_repo import get_repository


def lambda_handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    """Manage saved routes, journey history, and alert toggles."""
    try:
        user = extract_user(event, required=True)
        assert user is not None
        repo = get_repository()
        method = str(event.get("httpMethod", "GET")).upper()
        path_params = event.get("pathParameters") or {}
        journey_id = path_params.get("journeyId")

        if method == "GET":
            journeys = repo.list_journeys(user.user_id)
            return api_response(200, {"journeys": journeys})

        if method == "POST":
            body = parse_json_body(event)
            origin = body.get("origin")
            destination = body.get("destination")
            departure_iso = body.get("departureIso")
            if not origin or not destination or not departure_iso:
                raise ValueError("origin, destination, and departureIso are required.")
            dep_dt = date_parser.isoparse(str(departure_iso))
            if dep_dt.tzinfo is None:
                dep_dt = dep_dt.replace(tzinfo=timezone.utc)
            alert_enabled = bool(body.get("alertsEnabled", False))

            record = repo.create_journey(
                user.user_id,
                {
                    "origin": origin,
                    "destination": destination,
                    "departureIso": dep_dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
                    "departureEpoch": int(dep_dt.timestamp()),
                    "isSavedRoute": bool(body.get("isSavedRoute", True)),
                    "routeLabel": str(
                        body.get("routeLabel")
                        or f"{origin.get('label', 'Origin')} -> {destination.get('label', 'Destination')}"
                    ),
                    "latestRiskScore": body.get("latestRiskScore"),
                    "latestRiskBand": body.get("latestRiskBand", "UNKNOWN"),
                    "alertStatus": "ACTIVE" if alert_enabled else "NONE",
                    "lastAlertSentAt": 0,
                    "createdAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                },
            )
            return api_response(201, {"journey": record})

        if method == "PATCH":
            if not journey_id:
                raise ValueError("journeyId path parameter is required.")
            body = parse_json_body(event)
            updates: dict[str, Any] = {}
            if "isSavedRoute" in body:
                updates["isSavedRoute"] = bool(body["isSavedRoute"])
            if "alertsEnabled" in body:
                updates["alertStatus"] = "ACTIVE" if body["alertsEnabled"] else "NONE"
            if "latestRiskScore" in body:
                updates["latestRiskScore"] = body["latestRiskScore"]
            if "latestRiskBand" in body:
                updates["latestRiskBand"] = body["latestRiskBand"]
            updated = repo.update_journey(user.user_id, str(journey_id), updates)
            if not updated:
                return api_response(404, {"error": "Journey not found."})
            return api_response(200, {"journey": updated})

        if method == "DELETE":
            if not journey_id:
                raise ValueError("journeyId path parameter is required.")
            deleted = repo.delete_journey(user.user_id, str(journey_id))
            if not deleted:
                return api_response(404, {"error": "Journey not found."})
            return api_response(200, {"deleted": True, "journeyId": journey_id})

        return api_response(405, {"error": f"Unsupported method {method}"})
    except PermissionError as exc:
        return api_response(401, {"error": str(exc)})
    except ValueError as exc:
        return api_response(400, {"error": str(exc)})
    except Exception as exc:
        return api_response(500, {"error": f"Journeys operation failed: {exc}"})
