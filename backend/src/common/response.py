"""API Gateway proxy response and request parsing helpers."""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

from src.common.config import get_settings


class _DecimalEncoder(json.JSONEncoder):
    def default(self, obj: Any) -> Any:
        if isinstance(obj, Decimal):
            return int(obj) if obj % 1 == 0 else float(obj)
        return super().default(obj)


def api_response(status_code: int, payload: Any) -> dict[str, Any]:
    """Return an API Gateway Lambda proxy response with CORS headers."""
    settings = get_settings()
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": settings.allowed_origin,
            "Access-Control-Allow-Headers": "Content-Type,Authorization,X-Demo-User-Id,X-Demo-User-Email",
            "Access-Control-Allow-Methods": "GET,POST,PATCH,DELETE,OPTIONS",
        },
        "body": json.dumps(payload, cls=_DecimalEncoder),
    }


def parse_json_body(event: dict[str, Any]) -> dict[str, Any]:
    """Safely parse JSON body from an API Gateway event."""
    raw = event.get("body")
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError as exc:
        raise ValueError("Invalid JSON request body.") from exc
