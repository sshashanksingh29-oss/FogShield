"""Read-only HTTP adapter for FogShield's SAM planner modules."""
import json
import os
import time
from datetime import datetime, timezone, timedelta
from threading import Lock

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

os.environ.update(FOGSHIELD_ENV="local", AWS_EC2_METADATA_DISABLED="true",
                  FOGSHIELD_SECOND_ROUTER="https://routing.openstreetmap.de/routed-car",
                  FOGSHIELD_OSRM_URL="https://router.project-osrm.org")
from src.common.mock_routes import MOCK_PLACES
from src.handlers import analyze_route, geocode_search

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/assets", StaticFiles(directory="dist/assets"))
gate = Lock()
next_request = 0
reset_cache = time.monotonic() + 3600


@app.get("/")
@app.get("/planner")
def home():
    return FileResponse("dist/index.html", headers={"Cache-Control": "no-cache"})


@app.get("/healthz")
def health():
    return {"ok": True}


def reply(result):
    if result["statusCode"] >= 500:
        return JSONResponse({"error": "Planner unavailable. Please retry later."}, 503)
    return Response(result["body"], result["statusCode"], media_type="application/json",
                    headers={"Cache-Control": "no-store"})


@app.get("/api/locations/search")
def cities(q: str = ""):
    return reply(geocode_search.lambda_handler({"queryStringParameters": {"q": q[:80]}}))


def validate(data):
    if data.get("mode") == "train":
        return {"mode": "train", "from": data["from"], "date": data["date"]}
    when = datetime.fromisoformat(data["departureIso"].replace("Z", "+00:00"))
    delta = when - datetime.now(timezone.utc)
    if not timedelta(minutes=-5) <= delta <= timedelta(days=7):
        raise ValueError
    payload = {"departureIso": when.astimezone(timezone.utc).isoformat(),
               "includeAlternatives": data.get("includeAlternatives", True) is True}
    for key in ("origin", "destination"):
        point = data[key]
        payload[key] = next(p for p in MOCK_PLACES if
                            (p["lat"], p["lng"]) == (point["lat"], point["lng"]))
    return payload


def calculate(payload):
    global next_request, reset_cache
    busy = JSONResponse({"error": "Planner busy. Try again in a few seconds."}, 429)
    if not gate.acquire(blocking=False):
        return busy
    try:
        now = time.monotonic()
        if now < next_request:
            return busy
        next_request = now + 1.1
        cache = analyze_route.get_weather_cache()
        if now >= reset_cache or len(cache._store) > 1000:
            cache._store.clear()
            reset_cache = now + 3600
        return reply(analyze_route.lambda_handler({"body": json.dumps(payload)}))
    finally:
        gate.release()


@app.post("/api/routes/analyze")
async def analyze(request: Request):
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > 8192:
            return JSONResponse({"error": "Request too large."}, 413)
        raw.extend(chunk)
    try:
        payload = validate(json.loads(raw))
    except (KeyError, ValueError, TypeError, AttributeError, StopIteration, OverflowError, RecursionError):
        return JSONResponse({"error": "Select listed cities and a departure within seven days."}, 400)
    return await run_in_threadpool(calculate, payload)
