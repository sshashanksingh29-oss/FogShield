"""HTTP adapter for FogShield's SAM planner modules."""
import json
import os
import time
from datetime import datetime, timezone, timedelta
import asyncio
from threading import Lock
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
import httpx

from fastapi import FastAPI, Request
from starlette.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

os.environ.update(FOGSHIELD_ENV="local", AWS_EC2_METADATA_DISABLED="true",
                  FOGSHIELD_SECOND_ROUTER="https://routing.openstreetmap.de/routed-car",
                  FOGSHIELD_OSRM_URL="https://router.project-osrm.org")
from src.common.mock_routes import MOCK_PLACES
from src.handlers import analyze_route, geocode_search

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
from community import router as community_router
app.include_router(community_router)
app.add_middleware(GZipMiddleware, minimum_size=2048, compresslevel=1)
app.mount("/assets", StaticFiles(directory="dist/assets"))
gates = {"road": asyncio.Lock(), "train": asyncio.Lock()}
weather_lock = Lock()
cache_lock = Lock()
pending = {}
recent = {}
next_request = {"road": 0, "train": 0}
from collections import OrderedDict

class ForecastCache:
    """Evict one old entry at a time. Providers still check expiry and stale status."""
    def __init__(self, capacity=420):
        self.entries=OrderedDict()
        self.capacity=capacity
        self.lock=Lock()

    def get(self, coord_key, forecast_date):
        key=(coord_key, forecast_date)
        with self.lock:
            if key in self.entries:
                self.entries.move_to_end(key)
                return self.entries[key]

    def put(self, coord_key, forecast_date, payload, ttl_epoch):
        key=(coord_key,forecast_date)
        with self.lock:
            self.entries[key]=payload
            self.entries.move_to_end(key)
            if len(self.entries)>self.capacity:
                self.entries.popitem(last=False)

forecast_cache=ForecastCache()
primary_pool=ThreadPoolExecutor(max_workers=2)
backup_pool=ThreadPoolExecutor(max_workers=2)



@app.get("/")
@app.get("/planner")
@app.get("/dashboard")
@app.get("/saved")
@app.get("/hazards")
def home():
    # Let the official feed refresh while the visitor fills out the form.
    # No trip coordinates or paid weather calls are involved.
    EarlyWarnings()
    return FileResponse("dist/index.html", headers={"Cache-Control": "no-store"})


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
    if payload["includeAlternatives"] and data.get("phase") in ("main","other"):
        payload["phase"]=data["phase"]
    for key in ("origin", "destination"):
        point = data[key]
        payload[key] = next(p for p in MOCK_PLACES if
                            (p["lat"], p["lng"]) == (point["lat"], point["lng"]))
    return payload


class PublicWeather(analyze_route.OpenMeteoClient):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        from src.engine import station_check
        self.station_jobs = station_check.start()

    def fill_missing_visibility(self, series, samples):
        from src.engine.weatherapi_backup import fill
        if not hasattr(self, "backup_deadline"):
            self.backup_deadline = time.monotonic() + 8
        fill(series, samples, self.backup_deadline)

    def fetch_route_series(self, samples, start, end):
        from src.engine.weatherapi_backup import fill
        coords=[(p.lat,p.lng) for p in samples]
        started=time.monotonic()
        job=primary_pool.submit(self.fetch_hourly_series,coords,start,end)
        from concurrent.futures import wait
        done,_=wait([job],timeout=.8)
        overlap=False
        if not done and os.getenv("WEATHERAPI_KEY","").strip():
            # Only hedge slow calls. Keep the existing rate, quota and ETA checks.
            # Use the same cache and grouping as the final merge.
            overlap=True
            prefetch=backup_pool.submit(self.fill_missing_visibility,[None]*len(samples),samples)
        series=job.result()
        if overlap:
            from src.engine.weatherapi_backup import covers, needs_check
            if any(not covers(row,p.eta_dt) for row,p in zip(series,samples)):
                prefetch.result()
            elif any(needs_check(row,p.eta_dt) for row,p in zip(series,samples)):
                wait([prefetch],timeout=2.5)
        if overlap:
            # Expired request budget permits only cache reads, no duplicate calls.
            fill(series,samples,time.monotonic())
        else:
            self.fill_missing_visibility(series,samples)
        print(f"FogShield weather {time.monotonic()-started:.2f}s overlap={overlap}",flush=True)
        return series

    def _fetch_missing_batch(self, **kwargs):
        # Share provider rate limits across road and train calculations.
        with weather_lock:
            return super()._fetch_missing_batch(**kwargs)


from src.engine.weather_client import MET_NO_USER_AGENT
_secondary = httpx.Client(timeout=2.5, headers={"User-Agent": MET_NO_USER_AGENT})
_primary = httpx.Client(timeout=2.5, limits=httpx.Limits(keepalive_expiry=30))
_warning_pool = ThreadPoolExecutor(max_workers=1)
_warning_job = None

class EarlyWarnings:
    """Start the shared official check while OSRM is finding the route."""
    def __init__(self):
        global _warning_job
        self.started = time.monotonic()
        self.provider = analyze_route._SHARED_WARNING_PROVIDER
        with cache_lock:
            if _warning_job is None or _warning_job.done():
                _warning_job = _warning_pool.submit(self.provider.fetch_active_fog_warnings)
            self.job = _warning_job

    @property
    def check_stats(self):
        return self.provider.check_stats

    def fetch_active_fog_warnings(self):
        try:
            return self.job.result(timeout=max(0, self.started+4-time.monotonic()))
        except TimeoutError:
            # The shared refresh continues. Never imply there were no alerts.
            return [], "UNAVAILABLE", None


def calculate(payload):
    cache=forecast_cache
    # Reuse the HTTPS connection across batches. After the deadline skip further
    # batches in this analysis, retaining the existing stale/missing handling.
    warnings = EarlyWarnings()
    with nullcontext(_primary) as client:
        deadline = None
        def session():
            nonlocal deadline
            if deadline is None:
                deadline = time.monotonic() + 5
            if time.monotonic() >= deadline:
                raise TimeoutError("Weather request budget reached")
            return nullcontext(client)

        weather = PublicWeather(cache=cache, http_client_factory=session)
        secondary = analyze_route.MetNoClient(cache=cache, http_client_factory=lambda: nullcontext(_secondary))
        return analyze_route.lambda_handler({"body": json.dumps(payload)}, weather_client=weather,
                                            warning_provider=warnings, met_no_client=secondary)


async def produce(key, payload):
    mode = payload.get("mode", "road")
    gate = gates[mode]
    queued=time.monotonic()
    try:
        try:
            await asyncio.wait_for(gate.acquire(), timeout=35)
        except asyncio.TimeoutError:
            return None
        try:
            await asyncio.sleep(max(0, next_request[mode] - time.monotonic()))
            next_request[mode] = time.monotonic() + 1.1
            started = time.monotonic()
            print(f"FogShield queue {started-queued:.2f}s",flush=True)
            result = await run_in_threadpool(calculate, payload)
            print(f"FogShield {mode} analysis {time.monotonic()-started:.2f}s", flush=True)
            if (result["statusCode"] == 200 and len(result["body"]) <= 1500000
                    and '"warningStatus": "UNAVAILABLE"' not in result["body"]
                    and '"dataStatus": "UNAVAILABLE"' not in result["body"]):
                if len(recent) >= 6:
                    recent.pop(next(iter(recent)))
                recent[key] = (time.monotonic() + 20, result)
            return result
        finally:
            gate.release()
    finally:
        pending.pop(key, None)


async def schedule(payload):
    # One worker per Render container. Each distinct trip is computed once.
    key = json.dumps(payload, sort_keys=True)
    if key in recent and recent[key][0] > time.monotonic():
        return reply(recent[key][1])
    if key not in pending:
        if sum(json.loads(k).get("mode", "road") == payload.get("mode", "road") for k in pending) >= 3:
            return JSONResponse({"error": "Queue full. Try again in 30 seconds."}, 429)
        pending[key] = asyncio.create_task(produce(key, payload))
    result = await asyncio.shield(pending[key])
    if result is None:
        return JSONResponse({"error": "Long wait for weather services. Please retry shortly."}, 503)
    return reply(result)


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
    return await schedule(payload)
