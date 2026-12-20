"""Lambda handler for /api/hazards and /api/hazards/upload-url."""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Any

from src.common.auth import extract_user
from src.common.response import api_response, parse_json_body
from src.providers.dynamo_repo import get_repository
from src.providers.storage_alerts import get_storage_alert_service

VALID_HAZARD_TYPES = {'DENSE_FOG', 'ACCIDENT', 'ROADWORK', 'POTHOLE', 'WATERLOGGING', 'ROAD_CLOSED', 'LOW_VISIBILITY_INCIDENT', 'SMOKE_DUST', 'BREAKDOWN', 'ANIMALS', 'DEBRIS', 'SLIPPERY', 'TRAFFIC', 'SIGNAL_OUT', 'OTHER'}
VALID_SEVERITIES = {"LOW", "MEDIUM", "HIGH"}


def lambda_handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    """List community road hazards, issue S3 upload URLs, and store new reports."""
    try:
        method = str(event.get("httpMethod", "GET")).upper()
        path = str(event.get("path", "/api/hazards"))
        repo = get_repository()
        storage = get_storage_alert_service()

        if method == "GET":
            params = event.get("queryStringParameters") or {}
            bbox_keys = ("minLat", "maxLat", "minLng", "maxLng")
            if all(k in params for k in bbox_keys):
                hazards = repo.list_hazards(
                    min_lat=float(params["minLat"]),
                    max_lat=float(params["maxLat"]),
                    min_lng=float(params["minLng"]),
                    max_lng=float(params["maxLng"]),
                )
            else:
                hazards = repo.list_hazards()

            enriched = [
                {**h, "imageUrl": storage.create_view_url(h.get("imageKey"))}
                for h in hazards
            ]
            return api_response(200, {"hazards": enriched})

        if method == "POST" and path.endswith("/upload-url"):
            extract_user(event, required=True)
            body = parse_json_body(event)
            content_type = str(body.get("contentType", "image/jpeg"))
            size_bytes = int(body.get("sizeBytes", 0))
            if size_bytes > 5 * 1024 * 1024:
                raise ValueError("Hazard image must be 5 MB or smaller.")
            upload_info = storage.create_upload_url(content_type)
            return api_response(200, upload_info)

        if method == "POST":
            user = extract_user(event, required=True)
            assert user is not None
            body = parse_json_body(event)
            lat = float(body["lat"])
            lng = float(body["lng"])
            hazard_type = str(body.get("hazardType", "DENSE_FOG")).upper()
            severity = str(body.get("severity", "MEDIUM")).upper()
            description = str(body.get("description", "")).strip()

            if hazard_type not in VALID_HAZARD_TYPES:
                raise ValueError("Invalid hazardType.")
            if severity not in VALID_SEVERITIES:
                raise ValueError("Invalid severity.")
            if not description:
                raise ValueError("Description is required.")

            hazard_id = str(uuid.uuid4())
            now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            now_epoch = int(time.time())
            region_cell = f"{round(lat, 1):.1f}_{round(lng, 1):.1f}"
            record = repo.create_hazard(
                {
                    "hazardId": hazard_id,
                    "regionCell": region_cell,
                    "sortKey": f"{now_iso}#{hazard_id}",
                    "userId": user.user_id,
                    "lat": lat,
                    "lng": lng,
                    "hazardType": hazard_type,
                    "severity": severity,
                    "description": description[:400],
                    "imageKey": body.get("imageKey"),
                    "createdAt": now_iso,
                    "ttlEpoch": now_epoch + 43200,  # Auto-expire after 12 hours
                    "isMockData": False,
                }
            )
            record["imageUrl"] = storage.create_view_url(record.get("imageKey"))
            return api_response(201, {"hazard": record})

        return api_response(405, {"error": f"Unsupported method {method}"})
    except PermissionError as exc:
        return api_response(401, {"error": str(exc)})
    except (KeyError, ValueError) as exc:
        return api_response(400, {"error": str(exc)})
    except Exception as exc:
        return api_response(500, {"error": f"Hazards operation failed: {exc}"})
