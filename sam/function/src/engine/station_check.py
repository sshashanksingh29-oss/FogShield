"""Optional nearby airport context. Never substitute an airport for a road point."""
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime
import math
from threading import Lock
import time

import httpx

from .sampler import haversine_km

# Query a fixed northern India station set, never a visitor's location.
IDS = "VIDP,VISD,VIAG,VILK,VIKA,VICX,VIJP,VICG,VIDN,VIBN,VEAB,VIPT,VIBY"
_pool = ThreadPoolExecutor(max_workers=2)
_lock = Lock()
_jobs = {}
_client = httpx.Client(timeout=2.5, headers={"User-Agent":"FogShield/2.0 (+https://fogshield.onrender.com)"})
_pending = {}
_matched = {}


def _download(kind):
    try:
        params = {"ids": IDS, "format": "json"}
        if kind == "metar":
            params["hours"] = 6
        r = _client.get("https://aviationweather.gov/api/data/"+kind, params=params)
        if r.status_code == 204:
            return []
        r.raise_for_status()
        data = r.json()
        return data if isinstance(data,list) else None
    except (httpx.HTTPError,ValueError):
        return None


def start():
    with _lock:
        now = time.monotonic()
        for kind in ("taf","metar"):
            if kind not in _jobs or (_jobs[kind][0] <= now and _jobs[kind][1].done()):
                _jobs[kind] = now + (900 if kind=="taf" else 600), _pool.submit(_download,kind)
        return [pair[1] for pair in _jobs.values()]


def ready(jobs):
    wait(jobs, timeout=0.15)
    return [job.result() if job.done() and not job.exception() else None for job in jobs]


def _epoch(x):
    if type(x) in (int,float) and math.isfinite(x):
        return x
    dt = datetime.fromisoformat(str(x).replace("Z","+00:00"))
    if dt.tzinfo is None:
        raise ValueError
    return dt.timestamp()


def _metres(x):
    if x is None or isinstance(x,bool):
        return None
    try:
        miles = float(str(x).rstrip("+"))
        if 0 <= miles <= 100:
            return round(miles*1609.344)
    except ValueError:
        pass
    return None


def stations(rows,kind,now):
    latest = {}
    for row in rows or ():
        try:
            code = row["icaoId"]
            if code not in IDS.split(","):
                continue
            lat,lon = float(row["lat"]),float(row["lon"])
            if not (5<lat<38 and 65<lon<99):
                continue
            ts = _epoch(row["issueTime" if kind=="taf" else "obsTime"])
            if not 0 <= now-ts <= (12*3600 if kind=="taf" else 6*3600):
                continue
            if kind=="taf":
                if code in latest and latest[code][0]>=ts:
                    continue
                latest[code]=(ts,lat,lon,row)
            else:
                latest[(code,ts)]=(ts,lat,lon,row)
        except (TypeError,KeyError,ValueError,OverflowError,OSError):
            continue
    return list(latest.values())


def match_taf(point,eta,rows):
    candidates=[]
    for issued,lat,lon,row in rows:
        km = haversine_km(point.lat,point.lng,lat,lon)
        if km>20 or issued>eta or not isinstance(row.get("fcsts"),list):
            continue
        if {"CNL","NIL"} & set(str(row.get("rawTAF","")).split()):
            continue
        for group in row["fcsts"]:
            if not isinstance(group,dict):
                continue
            try:
                if not (_epoch(row["validTimeFrom"])<=eta<_epoch(row["validTimeTo"])
                        and _epoch(group["timeFrom"])<=eta<_epoch(group["timeTo"])):
                    continue
                raw=group.get("visib")
                v=_metres(raw)
                wx=str(group.get("wxString") or "").split()
                fog=any(word.endswith("FG") for word in wx)
                if v is None and not fog and "BR" not in wx:
                    continue
                bounded=str(raw).endswith("+")
                caution=fog or (v is not None and not bounded and v<1000)
                candidates.append(dict(station=row["icaoId"],km=round(km,1),
                    metres=v,atLeast=bounded,caution=caution,mist="BR" in wx,
                    conditional=bool(group.get("probability") or group.get("fcstChange") not in (None,"","FM")),
                    issued=issued,validUntil=_epoch(group["timeTo"])))
            except (TypeError,KeyError,ValueError,OverflowError,OSError):
                continue
    # Report adverse temporary groups explicitly as possibilities.
    return min(candidates,key=lambda x:(not x["caution"],not x["mist"],x["km"],
               x["metres"] if x["metres"] is not None else math.inf),default=None)


def audit(points,observations,now):
    """Opportunistic, in-memory visibility check. No route identifiers stored."""
    with _lock:
        for key in list(_pending):
            if key[1]<now-7*3600:
                del _pending[key]
        for stamp,lat,lon,row in observations:
            actual = _metres(row.get("visib"))
            if actual is None or str(row.get("visib")).endswith("+"):
                continue
            code=row["icaoId"]
            if (code,stamp) in _matched:
                continue
            choices=[(abs(eta-stamp),eta,v) for (station,eta),(issued,v) in _pending.items()
                     if code==station and abs(stamp-eta)<=900 and stamp-issued>=1800]
            if choices:
                _,eta,v=min(choices)
                del _pending[(code,eta)]
                _matched[(code,stamp)]=(abs(v-actual),actual<1000 and v>=1000,actual<1000)
        locations = {row["icaoId"]:(lat,lon) for _,lat,lon,row in observations}
        for code,(lat,lon) in locations.items():
            for p in points:
                if p["dataStatus"] not in ("LIVE","CACHED") or p["visibilityMeters"] is None:
                    continue
                eta=_epoch(p["etaIso"])
                if 1800<=eta-now<=86400 and haversine_km(p["lat"],p["lng"],lat,lon)<=5:
                    _pending.setdefault((code,eta),(now,p["visibilityMeters"]))
        for table in (_pending,_matched):
            while len(table)>512:
                table.pop(next(iter(table)))
        n=len(_matched)
        return dict(count=n,maeM=round(sum(v[0] for v in _matched.values())/n) if n else None,
                    misses=sum(v[1] for v in _matched.values()),lowCount=sum(v[2] for v in _matched.values()))
