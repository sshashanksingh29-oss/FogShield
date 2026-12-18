"""Local FastAPI development server wrapping AWS Lambda handlers."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

# Ensure backend/ is on sys.path when launched from any working directory
BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from src.common.config import get_settings
from src.handlers import (
    alert_scheduler,
    analyze_route,
    geocode_search,
    hazards,
    journeys,
    preferences,
)

app = FastAPI(title="FogShield Local Dev API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _to_lambda_event(
    request: Request,
    body_text: str | None = None,
    path_params: dict[str, str] | None = None,
) -> dict[str, Any]:
    return {
        "httpMethod": request.method,
        "path": request.url.path,
        "headers": dict(request.headers),
        "queryStringParameters": dict(request.query_params),
        "pathParameters": path_params or {},
        "body": body_text,
    }


def _to_fastapi_response(lambda_res: dict[str, Any]) -> Response:
    return Response(
        content=lambda_res.get("body", "{}"),
        status_code=int(lambda_res.get("statusCode", 200)),
        media_type="application/json",
    )


@app.get("/api/health")
async def health() -> dict[str, Any]:
    settings = get_settings()
    return {
        "status": "ok",
        "service": "FogShield",
        "env": settings.env,
        "region": settings.aws_region,
    }


@app.get("/api/locations/search")
async def search_locations(request: Request) -> Response:
    return _to_fastapi_response(geocode_search.lambda_handler(_to_lambda_event(request)))


@app.post("/api/routes/analyze")
async def route_analyze(request: Request) -> Response:
    raw = (await request.body()).decode("utf-8")
    return _to_fastapi_response(analyze_route.lambda_handler(_to_lambda_event(request, raw)))


@app.api_route("/api/journeys", methods=["GET", "POST"])
async def journeys_collection(request: Request) -> Response:
    raw = (await request.body()).decode("utf-8")
    return _to_fastapi_response(journeys.lambda_handler(_to_lambda_event(request, raw)))


@app.api_route("/api/journeys/{journey_id}", methods=["PATCH", "DELETE"])
async def journeys_item(journey_id: str, request: Request) -> Response:
    raw = (await request.body()).decode("utf-8")
    return _to_fastapi_response(
        journeys.lambda_handler(_to_lambda_event(request, raw, {"journeyId": journey_id}))
    )


@app.api_route("/api/hazards", methods=["GET", "POST"])
async def hazards_collection(request: Request) -> Response:
    raw = (await request.body()).decode("utf-8")
    return _to_fastapi_response(hazards.lambda_handler(_to_lambda_event(request, raw)))


@app.post("/api/hazards/upload-url")
async def hazards_upload_url(request: Request) -> Response:
    raw = (await request.body()).decode("utf-8")
    return _to_fastapi_response(hazards.lambda_handler(_to_lambda_event(request, raw)))


@app.api_route("/api/preferences", methods=["GET", "PUT"])
async def user_preferences(request: Request) -> Response:
    raw = (await request.body()).decode("utf-8")
    return _to_fastapi_response(preferences.lambda_handler(_to_lambda_event(request, raw)))


@app.post("/api/dev/run-alerts")
async def dev_run_alerts() -> dict[str, Any]:
    return alert_scheduler.lambda_handler({})


@app.put("/api/local-uploads/{object_key:path}")
async def local_upload_put(object_key: str, request: Request) -> dict[str, Any]:
    settings = get_settings()
    target = (settings.local_uploads_dir / object_key).resolve()
    if not str(target).startswith(str(settings.local_uploads_dir.resolve())):
        return {"error": "Invalid path"}
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(await request.body())
    return {"uploaded": True, "key": object_key}


@app.get("/api/local-uploads/{object_key:path}")
async def local_upload_get(object_key: str) -> Response:
    settings = get_settings()
    target = (settings.local_uploads_dir / object_key).resolve()
    if not target.exists() or not str(target).startswith(str(settings.local_uploads_dir.resolve())):
        return Response(content=json.dumps({"error": "Not found"}), status_code=404)
    suffix = target.suffix.lower()
    media = "image/png" if suffix == ".png" else "image/webp" if suffix == ".webp" else "image/jpeg"
    return Response(content=target.read_bytes(), media_type=media)
