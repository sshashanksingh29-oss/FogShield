"""Lambda handler for GET /api/locations/search."""

from __future__ import annotations

from typing import Any

from src.common.response import api_response
from src.providers.geo_provider import get_geo_provider


def lambda_handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    """Return matching places for source/destination autocomplete."""
    try:
        params = event.get("queryStringParameters") or {}
        query = str(params.get("q", ""))
        limit = min(15, max(1, int(params.get("limit", 8))))
        geo = get_geo_provider()
        places = geo.search_places(query=query, limit=limit)
        return api_response(200, {"places": places})
    except ValueError as exc:
        return api_response(400, {"error": str(exc)})
    except Exception as exc:
        return api_response(500, {"error": f"Location search failed: {exc}"})
