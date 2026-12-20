"""Optional server-side backup. Only query actual sampled route checkpoints."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import logging
import math
import os
from threading import Lock
import time

import httpx

from .weather_client import extract_snapshot_for_time

IST = timezone(timedelta(hours=5, minutes=30))
SOURCE = "WeatherAPI.com"
_cache = {}
_lock = Lock()
_resume = 0.0
# Process-local guardrail. Restarts clear this counter, so the provider's
# own quota and backoff remain authoritative.
_day = None
_calls = 0
DAILY_LIMIT = 3000
ROUTE_LIMIT = 72

# httpx INFO includes query parameters, including the provider key.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


def number(x):
    return x if type(x) in (int, float) and math.isfinite(x) else None


def parse(data):
    rows = {}
    for day in data["forecast"]["forecastday"]:
        for h in day["hour"]:
            t = datetime.fromtimestamp(h["time_epoch"], timezone.utc).isoformat()
            km = number(h.get("vis_km"))
            rows[t] = dict(time=t, visibility=km*1000 if km is not None and km >= 0 else None,
                           temperature_2m=number(h.get("temp_c")),
                           dew_point_2m=number(h.get("dewpoint_c")),
                           relative_humidity_2m=number(h.get("humidity")),
                           wind_speed_10m=number(h.get("wind_kph")),
                           precipitation=number(h.get("precip_mm")),
                           mist=(h.get("condition") or {}).get("code")==1030,
                           weather_code={1135:45, 1147:48}.get((h.get("condition") or {}).get("code")))
    if not any(r["visibility"] is not None for r in rows.values()):
        return None
    return {k:[rows[t][k] for t in sorted(rows)] for k in next(iter(rows.values()))}


def lookup(client, key, q, deadline):
    global _resume, _day, _calls
    with _lock:
        now = time.monotonic()
        cached = _cache.get(q)
        if cached and cached[0] > now:
            return dict(cached[1], data_status="CACHED")
        today = datetime.now(timezone.utc).date()
        if _day != today:
            _day, _calls = today, 0
        if now < _resume or now >= deadline or _calls >= DAILY_LIMIT:
            return None
        _calls += 1
    try:
        response = client.get("https://api.weatherapi.com/v1/forecast.json",
                              params=dict(key=key, q=q, days=3, aqi="no", alerts="no"),
                              timeout=2.5, follow_redirects=False)
        if response.status_code != 200:
            if response.status_code in (401,403,429) or response.status_code >= 500:
                delay = response.headers.get("Retry-After", "")
                delay = int(delay) if delay.isdecimal() else 300
                with _lock:
                    _resume = max(_resume, time.monotonic()+max(60,delay))
                logging.warning("WeatherAPI.com paused after HTTP %s", response.status_code)
            return None
        fields = parse(response.json())
        if not fields:
            return None
    except (httpx.HTTPError, ValueError, KeyError, TypeError, ArithmeticError, OSError, AttributeError):
        return None
    item = dict(hourly={"_models":{SOURCE:fields}}, source_name=SOURCE,
                fetched_at_iso=datetime.now(timezone.utc).isoformat(), data_status="LIVE")
    with _lock:
        if len(_cache) >= 256:
            _cache.pop(next(iter(_cache)))
        _cache[q] = (time.monotonic()+1800, item)
    return item


def covers(item, eta):
    if not item or item["data_status"] not in ("LIVE","CACHED"):
        return False
    h = item["hourly"]
    return any(extract_snapshot_for_time(m, eta, item["data_status"], item["fetched_at_iso"]).visibility_m
               is not None for m in (h.get("_models") or {"default":h}).values())


# Reuse established HTTPS connections between routes and planner requests.
_client = httpx.Client(limits=httpx.Limits(max_keepalive_connections=10, keepalive_expiry=30))

def fill(series, samples, deadline):
    key = os.getenv("WEATHERAPI_KEY","").strip()
    if not key:
        return
    today = datetime.now(IST).date()
    missing = [i for i,p in enumerate(samples)
               if 0 <= (p.eta_dt.astimezone(IST).date()-today).days < 3
               and not covers(series[i],p.eta_dt)]
    if not missing:
        return
    # Group duplicate checkpoints and reuse fresh forecasts even when the
    # request deadline or daily budget prevents further network calls.
    locations = {}
    for i in missing:
        p = samples[i]
        q = f"{p.lat:.4f},{p.lng:.4f}"
        locations.setdefault(q, []).append(i)

    def apply(q, item):
        for i in locations[q]:
            if covers(item, samples[i].eta_dt):
                series[i] = item

    uncached = []
    with _lock:
        now = time.monotonic()
        hits = {q: _cache[q][1] for q in locations if q in _cache and _cache[q][0] > now}
    for q in locations:
        if q in hits:
            apply(q, dict(hits[q], data_status="CACHED"))
        else:
            uncached.append(q)
    if not uncached or now >= deadline:
        return

    # Fetch both endpoints first. Bisect the longest remaining gap so
    # even a short time budget gives coverage across the whole route.
    n = len(uncached)
    order = [0, n-1] if n > 1 else [0]
    gaps = [(0, n-1)]
    while gaps and len(order) < ROUTE_LIMIT:
        a,b = max(gaps, key=lambda pair: pair[1]-pair[0])
        gaps.remove((a,b))
        if b-a <= 1:
            break
        mid = (a+b)//2
        order.append(mid)
        gaps.extend([(a,mid),(mid,b)])
    with ThreadPoolExecutor(max_workers=5) as pool:
        jobs = {q:pool.submit(lookup, _client, key, q, deadline)
                for q in (uncached[i] for i in order)}
        for q, job in jobs.items():
            apply(q, job.result())
