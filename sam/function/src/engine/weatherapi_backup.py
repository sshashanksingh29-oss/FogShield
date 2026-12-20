"""Optional server-side backup. Only query actual sampled route checkpoints."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import logging
import math
import os
from threading import Lock
from functools import lru_cache
import time

import httpx

from .weather_client import extract_snapshot_for_time

IST = timezone(timedelta(hours=5, minutes=30))
SOURCE = "WeatherAPI.com"
_cache = {}
_lock = Lock()
_resume = 0.0
_short_only_until = 0.0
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


@lru_cache(maxsize=256)
def _hour(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat()


def parse(data, requested=None):
    if requested is not None and "location" in data:
        from .sampler import haversine_km
        lat,lon = map(float, requested.split(","))
        a,b = (number(data["location"].get(k)) for k in ("lat","lon"))
        if a is None or b is None or not (-90<=a<=90 and -180<=b<=180) or haversine_km(lat,lon,a,b)>20:
            return None
    rows = {}
    for day in data["forecast"]["forecastday"]:
        for h in day["hour"]:
            t = _hour(h["time_epoch"])
            if t in rows:
                return None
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


def lookup(client, key, q, deadline, days=3):
    global _resume, _day, _calls, _short_only_until
    cache_key = (q, days, datetime.now(IST).date())
    with _lock:
        now = time.monotonic()
        cached = _cache.get(cache_key)
        if days>3 and now<_short_only_until:
            return None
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
                              params=dict(key=key, q=q, days=days, aqi="no", alerts="no"),
                              timeout=min(2.5, max(0.1, deadline-time.monotonic())), follow_redirects=False)
        if days>3 and response.status_code in (400,403):
            with _lock:
                _short_only_until=time.monotonic()+1800
            return None
        if response.status_code != 200:
            if response.status_code in (401,403,429) or response.status_code >= 500:
                delay = response.headers.get("Retry-After", "")
                delay = int(delay) if delay.isdecimal() else 300
                with _lock:
                    _resume = max(_resume, time.monotonic()+max(60,delay))
                logging.warning("WeatherAPI.com paused after HTTP %s", response.status_code)
            return None
        payload=response.json()
        if days>3 and 0<len(payload["forecast"]["forecastday"])<=3:
            with _lock:
                _short_only_until=time.monotonic()+1800
        fields = parse(payload,q)
        if not fields:
            return None
    except (httpx.HTTPError, ValueError, KeyError, TypeError, ArithmeticError, OSError, AttributeError):
        return None
    item = dict(hourly={"_models":{SOURCE:fields}}, source_name=SOURCE,
                fetched_at_iso=datetime.now(timezone.utc).isoformat(), data_status="LIVE")
    with _lock:
        if len(_cache) >= 256:
            _cache.pop(next(iter(_cache)))
        _cache[cache_key] = (time.monotonic()+1800, item)
    return item


def covers(item, eta):
    if not item or item["data_status"] not in ("LIVE","CACHED"):
        return False
    h = item["hourly"]
    return any(extract_snapshot_for_time(m, eta, item["data_status"], item["fetched_at_iso"]).visibility_m
               is not None for m in (h.get("_models") or {"default":h}).values())


# Reuse established HTTPS connections between routes and planner requests.
_client = httpx.Client(limits=httpx.Limits(max_keepalive_connections=10, keepalive_expiry=30))

# Share a bounded pool across road and rail. The provider quota and
# cooldown are still checked per call under the same lock.
_workers = ThreadPoolExecutor(max_workers=8)

def needs_check(item,eta):
    if not covers(item,eta):
        return True
    hourly=item["hourly"]
    models=hourly.get("_models") or {"Best match":hourly}
    if SOURCE in models:
        return False
    return sum(extract_snapshot_for_time(m,eta,item["data_status"],item["fetched_at_iso"]).visibility_m
               is not None for m in models.values())<2

def fill(series, samples, deadline):
    key = os.getenv("WEATHERAPI_KEY","").strip()
    if not key:
        return
    today = datetime.now(IST).date()
    missing = [i for i,p in enumerate(samples)
               if 0 <= (p.eta_dt.astimezone(IST).date()-today).days < 7
               and needs_check(series[i],p.eta_dt)]
    if not missing:
        return
    # Missing visibility takes precedence over optional second opinions.
    required={i for i in missing if not covers(series[i],samples[i].eta_dt)}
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
                # Retain primary fog codes even if that model has no
                # distance estimate. Do not mutate either provider cache.
                primary = series[i]
                h = primary.get("hourly") if primary else None
                if h and primary.get("data_status") in ("LIVE","CACHED"):
                    models = dict(h.get("_models") or {"Best match":h})
                    models.update(item["hourly"]["_models"])
                    series[i] = dict(item, hourly={"_models":models},
                        data_status="CACHED" if "CACHED" in (item["data_status"],primary["data_status"]) else "LIVE",
                        fetched_at_iso=min(primary["fetched_at_iso"],item["fetched_at_iso"]))
                else:
                    series[i] = item

    def horizon(q):
        # Include the hour after arrival for late night interpolation.
        last=max(samples[i].eta_dt for i in locations[q])+timedelta(minutes=59)
        return 7 if (last.astimezone(IST).date()-today).days>=3 else 3

    uncached = []
    with _lock:
        now=time.monotonic()
        hits={q:_cache.get((q,horizon(q),today)) for q in locations}
    for q,hit in hits.items():
        if hit and hit[0]>now:
            apply(q,dict(hit[1],data_status="CACHED"))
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
    order.sort(key=lambda i: not any(j in required for j in locations[uncached[i]]))
    if not required:
        deadline=min(deadline,time.monotonic()+2.5)
    from concurrent.futures import wait
    jobs = {_workers.submit(lookup, _client, key, uncached[i], deadline, horizon(uncached[i])): uncached[i]
            for i in order}
    done, pending = wait(jobs, timeout=max(0, deadline-time.monotonic()))
    for job in pending:
        job.cancel()
    for job in done:
        apply(jobs[job], job.result())
