"""Lambda handler for /api/preferences."""

from __future__ import annotations

from typing import Any

from src.common.auth import extract_user
from src.common.response import api_response, parse_json_body
from src.providers.dynamo_repo import get_repository
from src.providers.storage_alerts import get_storage_alert_service


def lambda_handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    """Get or update user UI and fog alert preferences."""
    try:
        user = extract_user(event, required=True)
        assert user is not None
        repo = get_repository()
        method = str(event.get("httpMethod", "GET")).upper()

        if method == "GET":
            prefs = repo.get_preferences(user.user_id, user.email)
            return api_response(200, {"preferences": prefs})

        if method == "PUT":
            body = parse_json_body(event)
            current = repo.get_preferences(user.user_id, user.email)
            updates: dict[str, Any] = {}

            if body.get("preferredLanguage") in ("en", "hi"):
                updates["preferredLanguage"] = body["preferredLanguage"]
            if body.get("theme") in ("light", "dark"):
                updates["theme"] = body["theme"]
            if body.get("riskThreshold") in ("MODERATE", "HIGH", "SEVERE"):
                updates["riskThreshold"] = body["riskThreshold"]

            if "alertsOptIn" in body:
                opt_in = bool(body["alertsOptIn"])
                updates["alertsOptIn"] = opt_in
                if opt_in and not current.get("snsSubscriptionArn"):
                    alert_svc = get_storage_alert_service()
                    updates["snsSubscriptionArn"] = alert_svc.subscribe_email(
                        str(body.get("email") or current.get("email") or user.email)
                    )

            updated = repo.put_preferences(user.user_id, updates)
            return api_response(200, {"preferences": updated})

        return api_response(405, {"error": f"Unsupported method {method}"})
    except PermissionError as exc:
        return api_response(401, {"error": str(exc)})
    except ValueError as exc:
        return api_response(400, {"error": str(exc)})
    except Exception as exc:
        return api_response(500, {"error": f"Preferences operation failed: {exc}"})
