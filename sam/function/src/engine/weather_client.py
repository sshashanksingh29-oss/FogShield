"""Multi-source weather forecast clients (Open-Meteo + MET Norway) with span-verified caching."""

from __future__ import annotations

import logging
import os
import time
from email.utils import parsedate_to_datetime

_resume_at = 0.0

def _pause_seconds(value):
    try:
        seconds = int(value)
    except (TypeError, ValueError):
        try:
            seconds = int(parsedate_to_datetime(value).timestamp() - time.time()) + 1
        except (ValueError, TypeError, AttributeError, OverflowError):
            seconds = 300
    return max(60, seconds)

import math
from bisect import bisect_left
from functools import lru_cache
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

import httpx

from src.common.config import get_settings

logger = logging.getLogger(__name__)

HOURLY_FIELDS = ",".join(
    [
        "visibility",
        "temperature_2m",
        "dew_point_2m",
        "relative_humidity_2m",
        "wind_speed_10m",
        "precipitation",
        "weather_code",
    ]
)

MODELS = {"gfs_global":"GFS", "ecmwf_ifs":"IFS"}


def split_models(item):
    """Keep model runs separate, with their common UTC time axis."""
    hourly = item.get("hourly") or {}
    units = item.get("hourly_units") or {}
    if item.get("utc_offset_seconds",0)!=0:
        raise ValueError("Expected UTC forecast hours")
    split = {}
    for suffix, name in MODELS.items():
        fields = {field:hourly[field+"_"+suffix] for field in HOURLY_FIELDS.split(",")
                  if field+"_"+suffix in hourly}
        if not fields or units.get("visibility_"+suffix,"m")!="m":
            continue
        split[name] = {"time":hourly.get("time",[]), **fields}
    if not split:
        if units.get("visibility","m")!="m":
            raise ValueError("Expected visibility in metres")
        return hourly
    # Root fields preserve compatibility for single-snapshot callers.
    return {**next(iter(split.values())), "_models":split}


MET_NO_URL = "https://api.met.no/weatherapi/locationforecast/2.0/complete"
MET_NO_USER_AGENT = "FogShieldStudentPrototype/1.0 (https://fogshield.onrender.com)"


@dataclass(frozen=True)
class WeatherSnapshot:
    """Weather metrics matched to a coordinate and estimated arrival time."""

    visibility_m: float | None
    temperature_c: float | None
    dew_point_c: float | None
    humidity_pct: float | None
    wind_speed_kmh: float | None
    precipitation_mm: float | None
    weather_code: int | None
    forecast_hour_iso: str
    data_status: str  # "LIVE" | "CACHED" | "STALE_CACHE" | "OUT_OF_RANGE" | "UNAVAILABLE"
    fetched_at_iso: str
    source_name: str = "Open-Meteo"
    fog_area_fraction: float | None = None
    low_cloud_pct: float | None = None
    visibility_hours: tuple = ()
    mist: bool = False
    cooling: bool = False


class WeatherCacheBackend:
    """Protocol-like base for weather cache implementations."""

    def get(self, coord_key: str, forecast_date: str) -> dict[str, Any] | None:
        return None

    def put(self, coord_key: str, forecast_date: str, payload: dict[str, Any], ttl_epoch: int) -> None:
        return None


def _grid_key(lat: float, lng: float) -> str:
    return f"{lat:.4f}_{lng:.4f}"


@lru_cache(maxsize=2048)
def _parse_utc_hour(iso_str: str) -> datetime:
    cleaned = iso_str.replace("Z", "+00:00")
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _hourly_covers_span(hourly_data: dict[str, Any], start_utc: datetime, end_utc: datetime) -> bool:
    times = hourly_data.get("time") or []
    if not times:
        return False
    first_dt = _parse_utc_hour(times[0])
    last_dt = _parse_utc_hour(times[-1])
    return first_dt <= start_utc + timedelta(hours=1) and last_dt >= end_utc - timedelta(hours=1)


def _lerp_optional(a: Any, b: Any, weight: float) -> float | None:
    if a is None or b is None:
        return None
    return round(float(a) + (float(b) - float(a)) * weight, 2)


@lru_cache(maxsize=64)
def _timeline(times):
    parsed = tuple(_parse_utc_hour(t) for t in times)
    if any(a >= b for a,b in zip(parsed, parsed[1:])):
        return ()
    return parsed


def extract_snapshot_for_time(
    hourly_data: dict[str, list[Any]],
    target_dt: datetime,
    data_status: str,
    fetched_at_iso: str,
    source_name: str = "Open-Meteo",
) -> WeatherSnapshot:
    """Interpolate hourly forecast metrics to target_dt (preserving exact hour matches)."""
    times: list[str] = hourly_data.get("time") or []
    if not times:
        return WeatherSnapshot(
            visibility_m=None,
            temperature_c=None,
            dew_point_c=None,
            humidity_pct=None,
            wind_speed_kmh=None,
            precipitation_mm=None,
            weather_code=None,
            forecast_hour_iso=target_dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
            data_status="OUT_OF_RANGE" if data_status == "OUT_OF_RANGE" else "UNAVAILABLE",
            fetched_at_iso=fetched_at_iso,
            source_name=source_name,
        )

    target_utc = (
        target_dt.astimezone(timezone.utc)
        if target_dt.tzinfo
        else target_dt.replace(tzinfo=timezone.utc)
    )
    try:
        parsed_times = _timeline(tuple(times))
    except (ValueError, AttributeError, TypeError, OverflowError):
        parsed_times = ()
    if not parsed_times:
        return extract_snapshot_for_time({}, target_dt, "UNAVAILABLE", fetched_at_iso, source_name)
    after_idx = min(bisect_left(parsed_times, target_utc), len(parsed_times)-1)
    before_idx = after_idx if parsed_times[after_idx] == target_utc else max(0,after_idx-1)
    best_idx = min((before_idx,after_idx),key=lambda i:abs(parsed_times[i]-target_utc))
    gap_hours = abs((parsed_times[best_idx] - target_utc).total_seconds()) / 3600.0
    if target_utc < parsed_times[0] or target_utc > parsed_times[-1] or gap_hours > 1:
        return extract_snapshot_for_time({}, target_dt, "OUT_OF_RANGE", fetched_at_iso, source_name)
    effective_status = data_status

    def _pick(key: str, idx: int) -> Any:
        arr = hourly_data.get(key)
        if not isinstance(arr,(tuple,list)) or idx < 0 or idx >= len(arr):
            return None
        v = arr[idx]
        if key == "mist":
            return v is True
        if type(v) not in (float,int) or not math.isfinite(v):
            return None
        if key=="relative_humidity_2m" and not 0<=v<=100:
            return None
        if key in ("wind_speed_10m","precipitation") and v<0:
            return None
        if key in ("temperature_2m","dew_point_2m") and not -100<=v<=65:
            return None
        return v

    span_sec = (parsed_times[after_idx] - parsed_times[before_idx]).total_seconds()
    if span_sec > 3600:
        return extract_snapshot_for_time({}, target_dt, "UNAVAILABLE", fetched_at_iso, source_name)
    def visibility(idx):
        v = _pick("visibility",idx)
        return v if type(v) in (int,float) and math.isfinite(v) and v>=0 else None

    samples = tuple((parsed_times[i].isoformat(),visibility(i)) for i in dict.fromkeys([before_idx,after_idx]))
    if before_idx != after_idx and 0 < span_sec <= 3600:
        weight = (target_utc - parsed_times[before_idx]).total_seconds() / span_sec
        vis = _lerp_optional(visibility(before_idx), visibility(after_idx), weight) if all(v is not None for _,v in samples) else None
        temp = _lerp_optional(_pick("temperature_2m", before_idx), _pick("temperature_2m", after_idx), weight)
        dew = _lerp_optional(_pick("dew_point_2m", before_idx), _pick("dew_point_2m", after_idx), weight)
        rh = _lerp_optional(
            _pick("relative_humidity_2m", before_idx),
            _pick("relative_humidity_2m", after_idx),
            weight,
        )
        wind = _lerp_optional(_pick("wind_speed_10m", before_idx), _pick("wind_speed_10m", after_idx), weight)
        precip = _lerp_optional(_pick("precipitation", before_idx), _pick("precipitation", after_idx), weight)
        c_before = _pick("weather_code", before_idx)
        c_after = _pick("weather_code", after_idx)
        # Preserve fog WMO code if either bracketing hour signals fog
        if c_before in (45, 48):
            raw_code = c_before
        elif c_after in (45, 48):
            raw_code = c_after
        else:
            raw_code = _pick("weather_code", best_idx)
    else:
        vis = visibility(best_idx)
        temp = _pick("temperature_2m", best_idx)
        dew = _pick("dew_point_2m", best_idx)
        rh = _pick("relative_humidity_2m", best_idx)
        wind = _pick("wind_speed_10m", best_idx)
        precip = _pick("precipitation", best_idx)
        raw_code = _pick("weather_code", best_idx)

    # Compare forecasts at the same location two hours apart. No hour-of-day prior.
    prev = before_idx-2
    cooling = False
    if prev>=0 and (parsed_times[before_idx]-parsed_times[prev]).total_seconds()==7200:
        t0,d0 = _pick("temperature_2m",prev),_pick("dew_point_2m",prev)
        t1,d1 = _pick("temperature_2m",before_idx),_pick("dew_point_2m",before_idx)
        if None not in (t0,d0,t1,d1) and t0>=d0 and t1>=d1:
            cooling = t0-t1>=1 and (t0-d0)-(t1-d1)>=0.5
    if temp is not None and dew is not None and dew>temp+0.5:
        dew = None
    return WeatherSnapshot(
        cooling=cooling,
        visibility_m=round(float(vis), 1) if vis is not None else None,
        temperature_c=round(float(temp), 1) if temp is not None else None,
        dew_point_c=round(float(dew), 1) if dew is not None else None,
        humidity_pct=round(float(rh), 1) if rh is not None else None,
        wind_speed_kmh=round(float(wind), 1) if wind is not None else None,
        precipitation_mm=round(float(precip), 2) if precip is not None else None,
        weather_code=int(raw_code) if raw_code is not None else None,
        forecast_hour_iso=parsed_times[best_idx].isoformat().replace("+00:00", "Z"),
        data_status=effective_status,
        visibility_hours=samples,
        mist=any(_pick("mist",i) is True for i in (before_idx,after_idx)),
        fetched_at_iso=fetched_at_iso,
        source_name=source_name,
    )


class OpenMeteoClient:
    """Batched Open-Meteo client with span-verified caching and stale fallback."""

    def __init__(
        self,
        cache: WeatherCacheBackend | None = None,
        http_client_factory: Callable[[], httpx.Client] | None = None,
    ) -> None:
        self.settings = get_settings()
        self.cache = cache or WeatherCacheBackend()
        self._http_client_factory = http_client_factory or (
            lambda: httpx.Client(timeout=8.0)
        )

    def fetch_hourly_series(
        self,
        coordinates: list[tuple[float, float]],
        start_dt: datetime,
        end_dt: datetime,
    ) -> list[dict[str, Any]]:
        """Fetch hourly forecast payloads for each coordinate, verifying cached time span."""
        now_utc = datetime.now(timezone.utc)
        now_epoch = int(now_utc.timestamp())
        start_utc = (
            start_dt.astimezone(timezone.utc)
            if start_dt.tzinfo
            else start_dt.replace(tzinfo=timezone.utc)
        )
        end_utc = (
            end_dt.astimezone(timezone.utc)
            if end_dt.tzinfo
            else end_dt.replace(tzinfo=timezone.utc)
        )

        # Open-Meteo forecast horizon check (~16 days ahead, up to 2 days past)
        if start_utc > now_utc + timedelta(days=15) or end_utc < now_utc - timedelta(days=2):
            return [
                {
                    "hourly": {},
                    "data_status": "OUT_OF_RANGE",
                    "fetched_at_iso": now_utc.isoformat().replace("+00:00", "Z"),
                    "source_name": "Open-Meteo",
                }
                for _ in coordinates
            ]

        date_bucket = f"gfs-ifs-v1_{start_utc.strftime('%Y-%m-%d')}_{end_utc.strftime('%Y-%m-%d')}"
        results: list[dict[str, Any] | None] = [None] * len(coordinates)
        missing_indices: list[int] = []

        for idx, (lat, lng) in enumerate(coordinates):
            cached = self.cache.get(_grid_key(lat, lng), date_bucket)
            if (
                cached
                and cached.get("ttlEpoch", 0) > now_epoch
                and _hourly_covers_span(cached.get("hourly", {}), start_utc, end_utc)
            ):
                results[idx] = {
                    "hourly": cached["hourly"],
                    "data_status": "CACHED",
                    "fetched_at_iso": cached["fetchedAtIso"],
                    "source_name": "Open-Meteo",
                }
            else:
                missing_indices.append(idx)

        batch_size = 40 if os.getenv("FOGSHIELD_SECOND_ROUTER") else 20
        def fetch_batch(start):
            self._fetch_missing_batch(
                coordinates=coordinates,
                missing_indices=missing_indices[start:start+batch_size],
                date_bucket=date_bucket,
                start_utc=start_utc,
                end_utc=end_utc,
                now_utc=now_utc,
                results=results,
            )

        # Workers fill disjoint indexes in the original waypoint order.
        if os.getenv("FOGSHIELD_SECOND_ROUTER"):
            # Render serializes analyses. Stop network requests after a 429.
            for start in range(0, len(missing_indices), batch_size):
                fetch_batch(start)
        elif len(missing_indices) > 20:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=2) as pool:
                list(pool.map(fetch_batch, range(0, len(missing_indices), batch_size)))
        elif missing_indices:
            fetch_batch(0)

        return [
            item
            if item is not None
            else {
                "hourly": {},
                "data_status": "UNAVAILABLE",
                "fetched_at_iso": now_utc.isoformat().replace("+00:00", "Z"),
                "source_name": "Open-Meteo",
            }
            for item in results
        ]

    def _fetch_missing_batch(
        self,
        coordinates: list[tuple[float, float]],
        missing_indices: list[int],
        date_bucket: str,
        start_utc: datetime,
        end_utc: datetime,
        now_utc: datetime,
        results: list[dict[str, Any] | None],
    ) -> None:
        global _resume_at
        lats = ",".join(f"{coordinates[i][0]:.4f}" for i in missing_indices)
        lngs = ",".join(f"{coordinates[i][1]:.4f}" for i in missing_indices)
        params = {
            "latitude": lats,
            "longitude": lngs,
            "hourly": HOURLY_FIELDS,
            "models": ",".join(MODELS),
            "timezone": "UTC",
            "start_date": (start_utc - timedelta(hours=3)).strftime("%Y-%m-%d"),
            "end_date": (end_utc + timedelta(hours=6)).strftime("%Y-%m-%d"),
        }
        now_iso = now_utc.isoformat().replace("+00:00", "Z")
        ttl_epoch = int(
            (now_utc + timedelta(minutes=self.settings.weather_cache_ttl_minutes)).timestamp()
        )

        try:
            if time.monotonic() < _resume_at:
                raise RuntimeError("Open-Meteo cooldown")
            with self._http_client_factory() as client:
                for attempt in range(2):
                    resp = client.get(self.settings.open_meteo_base_url, params=params)
                    if resp.status_code == 429 and os.getenv("FOGSHIELD_SECOND_ROUTER"):
                        _resume_at = time.monotonic() + _pause_seconds(resp.headers.get("Retry-After"))
                        logger.warning("Open-Meteo 429. Pausing for %d seconds", _resume_at-time.monotonic())
                        raise RuntimeError("Open-Meteo cooldown")
                    if not attempt and resp.status_code in (400,422):
                        params.pop("models")
                        continue
                    resp.raise_for_status()
                    payload = resp.json()
                    items = payload if isinstance(payload, list) else [payload]
                    if len(items)!=len(missing_indices):
                        raise ValueError("Unexpected number of Open-Meteo locations")
                    forecasts = [split_models(item) for item in items]
                    def has_visibility(h):
                        return any(v is not None for m in h.get("_models",{"default":h}).values()
                                   for v in m.get("visibility") or [])
                    if not attempt and not any(map(has_visibility,forecasts)):
                        params.pop("models")
                        continue
                    break
            for pos, orig_idx in enumerate(missing_indices):
                hourly = forecasts[pos]
                lat, lng = coordinates[orig_idx]
                self.cache.put(
                    _grid_key(lat, lng),
                    date_bucket,
                    {
                        "hourly": hourly,
                        "fetchedAtIso": now_iso,
                        "fetchedEpoch": int(now_utc.timestamp()),
                        "ttlEpoch": ttl_epoch,
                    },
                    ttl_epoch=ttl_epoch,
                )
                results[orig_idx] = {
                    "hourly": hourly,
                    "data_status": "LIVE",
                    "fetched_at_iso": now_iso,
                    "source_name": "Open-Meteo",
                }
        except Exception as exc:
            if time.monotonic() >= _resume_at:
                logger.warning("Forecast unavailable: %s", type(exc).__name__)
            stale_cutoff = int(
                (now_utc - timedelta(hours=self.settings.weather_stale_max_hours)).timestamp()
            )
            for orig_idx in missing_indices:
                lat, lng = coordinates[orig_idx]
                cached = self.cache.get(_grid_key(lat, lng), date_bucket)
                if (
                    cached
                    and cached.get("fetchedEpoch", 0) >= stale_cutoff
                    and _hourly_covers_span(cached.get("hourly", {}), start_utc, end_utc)
                ):
                    results[orig_idx] = {
                        "hourly": cached["hourly"],
                        "data_status": "STALE_CACHE",
                        "fetched_at_iso": cached["fetchedAtIso"],
                        "source_name": "Open-Meteo",
                    }
                else:
                    results[orig_idx] = {
                        "hourly": {},
                        "data_status": "UNAVAILABLE",
                        "fetched_at_iso": now_iso,
                        "source_name": "Open-Meteo",
                    }


from threading import Lock
_met_lock = Lock()
_met_next = 0.0
_met_pause = 0.0

def _reserve_met(deadline):
    global _met_next
    with _met_lock:
        now=time.monotonic()
        start=max(now,_met_next)
        if now<_met_pause or start>=deadline:
            return False
        _met_next=start+0.085
    if start>now:
        time.sleep(start-now)
    return _met_pause<=time.monotonic()<deadline

class MetNoClient:
    """Secondary free forecast provider via MET Norway Locationforecast 2.0 (CC BY 4.0)."""

    def __init__(
        self,
        cache: WeatherCacheBackend | None = None,
        http_client_factory: Callable[[], httpx.Client] | None = None,
    ) -> None:
        self.cache = cache or WeatherCacheBackend()
        self._windows = {}
        self._http_client_factory = http_client_factory or (
            lambda: httpx.Client(timeout=4.0, headers={"User-Agent": MET_NO_USER_AGENT})
        )

    def fetch_point_forecast(
        self,
        lat: float,
        lng: float,
        target_dt: datetime,
    ) -> dict[str, Any]:
        """Fetch nearest MET Norway forecast details (including fog_area_fraction)."""
        now_utc = datetime.now(timezone.utc)
        now_iso = now_utc.isoformat().replace("+00:00", "Z")
        target_utc = (
            target_dt.astimezone(timezone.utc)
            if target_dt.tzinfo
            else target_dt.replace(tzinfo=timezone.utc)
        )
        global _met_pause
        bounded = hasattr(self, "route_deadline")
        cache_bucket = "metno-series-v2" if bounded else f"metno_{target_utc.strftime('%Y-%m-%d')}"
        cached = self.cache.get(_grid_key(lat, lng), cache_bucket)

        timeseries: list[dict[str, Any]] = []
        status = "LIVE"
        fetched_at = now_iso

        if cached and cached.get("ttlEpoch", 0) > int(now_utc.timestamp()):
            timeseries = cached.get("hourly", {}).get("timeseries", [])
            status = "CACHED"
            fetched_at = cached.get("fetchedAtIso", now_iso)
        else:
            try:
                if bounded and not _reserve_met(self.route_deadline):
                    return {"dataStatus":"UNAVAILABLE"}
                with self._http_client_factory() as client:
                    resp = client.get(
                        MET_NO_URL,
                        **({"timeout":min(2.5,max(.1,self.route_deadline-time.monotonic()))} if bounded else {}),
                        params={"lat": round(lat, 4), "lon": round(lng, 4)},
                    )
                    if bounded and resp.status_code in (403,429):
                        with _met_lock:
                            _met_pause=max(_met_pause,time.monotonic()+_pause_seconds(resp.headers.get("Retry-After")))
                    resp.raise_for_status()
                    data = resp.json()
                timeseries = data.get("properties", {}).get("timeseries", [])
                ttl_epoch = int((now_utc + timedelta(minutes=45)).timestamp())
                if bounded:
                    # Retain only the fields used by ETA checks and the five-day outlook.
                    compact=[]
                    for row in timeseries:
                        d=row["data"]
                        details=d["instant"]["details"]
                        filtered={"instant":{"details":{k:details[k] for k in (
                            "relative_humidity","air_temperature","dew_point_temperature","wind_speed",
                            "fog_area_fraction","cloud_area_fraction_low") if k in details}}}
                        for period in ("next_1_hours","next_6_hours"):
                            if period in d:
                                filtered[period]={"summary":d[period].get("summary",{})}
                        compact.append({"time":row["time"],"data":filtered})
                    timeseries=compact
                    if resp.headers.get("Expires"):
                        try:
                            ttl_epoch=max(ttl_epoch,int(parsedate_to_datetime(resp.headers["Expires"]).timestamp()))
                        except (ValueError,TypeError,OverflowError):
                            pass
                self.cache.put(
                    _grid_key(lat, lng),
                    cache_bucket,
                    {
                        "hourly": {"timeseries": timeseries},
                        "fetchedAtIso": now_iso,
                        "fetchedEpoch": int(now_utc.timestamp()),
                        "ttlEpoch": ttl_epoch,
                    },
                    ttl_epoch=ttl_epoch,
                )
            except Exception as exc:
                logger.info("MET Norway secondary fetch skipped/unavailable: %s", exc)
                return {
                    "dataStatus": "UNAVAILABLE",
                    "sourceName": "MET Norway",
                    "fetchedAtIso": now_iso,
                    "fogAreaFraction": None,
                    "lowCloudPct": None,
                    "humidityPct": None,
                    "dewPointC": None,
                    "temperatureC": None,
                }

        # Keep a request-local copy for alternative departure hours. Do not
        # fetch a new forecast for each slot or rely on UTC date boundaries.
        self._windows[_grid_key(lat,lng)] = (timeseries,status,fetched_at,time.monotonic())
        return self._select(timeseries,status,fetched_at,target_utc)

    def outlook(self,lat,lng,target):
        """Coarse planning only. No extrapolation or invented visibility."""
        packet=self._windows.get(_grid_key(lat,lng))
        if not packet or time.monotonic()-packet[3]>2700:
            return None
        rows=packet[0]
        target=target.astimezone(timezone.utc)
        series=[(_parse_utc_hour(row["time"]),row) for row in rows]
        if not series or target<series[0][0] or target>series[-1][0]:
            return None
        stamp,row=min(series,key=lambda pair:abs(pair[0]-target))
        if abs(stamp-target)>timedelta(hours=3):
            return None
        d=row["data"]["instant"]["details"]
        rh,t,dew,wind,frac=(d.get(k) for k in ("relative_humidity","air_temperature","dew_point_temperature","wind_speed","fog_area_fraction"))
        def valid(x,a,b):
            return type(x) in (int,float) and a<=x<=b
        period=next((r for dt,r in reversed(series) if dt<=target),{})
        data=period.get("data",{})
        hours=1 if data.get("next_1_hours") else 6
        symbol=data.get(f"next_{hours}_hours",{}).get("summary",{}).get("symbol_code","")
        if target-_parse_utc_hour(period["time"])<timedelta(hours=hours) and str(symbol).split("_")[0]=="fog":
            return "POSSIBLE"
        if valid(frac,25,100):
            return "POSSIBLE"
        if not (valid(rh,0,100) and valid(wind,0,150) and valid(t,-100,65)):
            return None
        if rh>=90 and wind*3.6<=10 and (dew is None or (valid(dew,-100,t) and t-dew<=2)):
            return "POSSIBLE"
        if rh<80 and (dew is None or (valid(dew,-100,t) and t-dew>3)):
            return "WEAK"
        return "UNCERTAIN"

    def window_check(self,lat,lng,target):
        packet=getattr(self,"_windows",{}).get(_grid_key(lat,lng))
        if not packet or time.monotonic()-packet[3]>2700:
            return None
        return self._select(*packet[:3],target.astimezone(timezone.utc))

    @staticmethod
    def _select(timeseries,status,fetched_at,target_utc):
        if not timeseries:
            return {
                "dataStatus": "UNAVAILABLE",
                "sourceName": "MET Norway",
                "fetchedAtIso": fetched_at,
                "fogAreaFraction": None,
                "lowCloudPct": None,
                "humidityPct": None,
                "dewPointC": None,
                "temperatureC": None,
            }

        best = min(
            timeseries,
            key=lambda item: abs((_parse_utc_hour(item["time"]) - target_utc).total_seconds()),
        )
        gap_hours = abs((_parse_utc_hour(best["time"]) - target_utc).total_seconds()) / 3600.0
        if gap_hours > 0.5:
            return {
                "dataStatus": "OUT_OF_RANGE",
                "sourceName": "MET Norway",
                "fetchedAtIso": fetched_at,
                "fogAreaFraction": None,
                "lowCloudPct": None,
                "humidityPct": None,
                "dewPointC": None,
                "temperatureC": None,
            }

        details = best.get("data", {}).get("instant", {}).get("details", {})
        def value(key,low,high):
            x = details.get(key)
            return x if type(x) in (int,float) and low<=x<=high else None
        wind = value("wind_speed",0,150)
        # Instantaneous values use nearest time, period symbols cover [start,end).
        period = next((r for r in timeseries if timedelta(0) <=
                       target_utc-_parse_utc_hour(r["time"]) < timedelta(hours=1)),{})
        symbol = period.get("data",{}).get("next_1_hours",{}).get("summary",{}).get("symbol_code","")
        return {
            "dataStatus": status,
            "sourceName": "MET Norway",
            "fetchedAtIso": fetched_at,
            "forecastTimeIso": best["time"],
            "periodStartIso": period.get("time") if symbol else None,
            "fogSymbol": str(symbol).split("_")[0]=="fog",
            "fogAreaFraction": value("fog_area_fraction",0,100),
            "lowCloudPct": value("cloud_area_fraction_low",0,100),
            "humidityPct": value("relative_humidity",0,100),
            "dewPointC": value("dew_point_temperature",-100,65),
            "temperatureC": value("air_temperature",-100,65),
            "windSpeedKmh": (
                round(wind * 3.6, 1)
                if wind is not None
                else None
            ),
        }
