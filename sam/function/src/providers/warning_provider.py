"""Official weather warning provider via NDMA SACHET CAP v1.2 public feeds.

Attribution: Alerts sourced from NDMA SACHET (sachet.ndma.gov.in) aggregating
India Meteorological Department (IMD) and State Disaster Management Authorities (SDMA).
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any, Callable

import httpx
from dateutil import parser as date_parser

logger = logging.getLogger(__name__)

SACHET_RSS_URL = "https://sachet.ndma.gov.in/cap_public_website/rss/rss_india.xml"
SACHET_CAP_URL = "https://sachet.ndma.gov.in/cap_public_website/FetchXMLFile"
SACHET_POLYGON_URL = "https://sachet.ndma.gov.in/cap_public_website/FetchPolygonXMLFile"

CAP_NS = {"cap": "urn:oasis:names:tc:emergency:cap:1.2"}
FOG_EVENT_KEYWORDS = ("fog", "mist", "low visibility", "poor visibility", "reduced visibility",
                      "कोहर", "धुंध", "धुन्ध", "कुहास", "दृश्यता", "ਧੁੰਦ", "دھند")


def _fog_text(value):
    value = value.casefold()
    return bool(re.search(r"\b(?:fog|foggy|mist|misty)\b", value)) or any(
        word in value for word in FOG_EVENT_KEYWORDS[2:])


def _feed_entries(text):
    """Accept RSS items and the human-readable anchor list published by SACHET."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        root = None
    entries = {}
    if root is not None:
        for item in root.findall(".//{*}item"):
            label = " ".join(item.itertext())
            for ident in re.findall(r"FetchXMLFile\?identifier=(\d+)", label, re.I):
                entries[ident] = label
    for ident, summary in re.findall(r"""FetchXMLFile\?identifier=(\d+)["'][^>]*>(.*?)</a>""",
                                      text, flags=re.I|re.S):
        entries.setdefault(ident, re.sub("<[^>]*>", " ", summary))
    return list(entries.items())


# Regional corridor aliases so regional IMD bulletins (e.g. "East Uttar Pradesh")
# still match known corridor cities when polygon geometry is missing or coarse.
CITY_REGION_ALIASES: dict[str, tuple[str, ...]] = {
    "lucknow": ("lucknow", "east uttar pradesh", "uttar pradesh", "awadh"),
    "kanpur": ("kanpur", "east uttar pradesh", "west uttar pradesh", "uttar pradesh", "unnao"),
    "agra": ("agra", "west uttar pradesh", "uttar pradesh", "mathura"),
    "mathura": ("mathura", "west uttar pradesh", "uttar pradesh"),
    "noida": ("noida", "gautam buddha nagar", "ncr", "west uttar pradesh"),
    "new delhi": ("delhi", "new delhi", "ncr"),
    "delhi": ("delhi", "new delhi", "ncr"),
    "chandigarh": ("chandigarh", "punjab", "haryana"),
    "ambala": ("ambala", "haryana"),
    "karnal": ("karnal", "haryana"),
    "panipat": ("panipat", "haryana"),
    "jaipur": ("jaipur", "east rajasthan", "rajasthan"),
    "gurugram": ("gurugram", "gurgaon", "haryana", "ncr"),
    "meerut": ("meerut", "west uttar pradesh", "uttar pradesh"),
    "haridwar": ("haridwar", "uttarakhand"),
}


def _parse_iso(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        dt = date_parser.isoparse(raw.strip())
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def _point_in_polygon(lat: float, lng: float, polygon: list[tuple[float, float]]) -> bool:
    """Ray-casting point-in-polygon check for (lat, lng) vertices."""
    if len(polygon) < 3:
        return False
    inside = False
    j = len(polygon) - 1
    for i in range(len(polygon)):
        yi, xi = polygon[i]
        yj, xj = polygon[j]
        intersects = ((yi > lat) != (yj > lat)) and (
            lng < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-12) + xi
        )
        if intersects:
            inside = not inside
        j = i
    return inside


def _polygon_bbox_near(
    lat: float,
    lng: float,
    polygon: list[tuple[float, float]],
    buffer_deg: float = 0.15,
) -> bool:
    if not polygon:
        return False
    lats = [p[0] for p in polygon]
    lngs = [p[1] for p in polygon]
    return (
        min(lats) - buffer_deg <= lat <= max(lats) + buffer_deg
        and min(lngs) - buffer_deg <= lng <= max(lngs) + buffer_deg
    )


def parse_cap_xml(xml_text: str, polygons: list[list[tuple[float, float]]] | None = None) -> dict[str, Any] | None:
    """Parse a CAP v1.2 XML alert into a normalized warning dictionary."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return None

    if (root.findtext("cap:status", namespaces=CAP_NS) != "Actual"
            or root.findtext("cap:msgType", namespaces=CAP_NS) not in ("Alert", "Update")):
        return None
    identifier = root.findtext("cap:identifier", default="", namespaces=CAP_NS)
    sender = root.findtext("cap:sender", default="IMD / SACHET", namespaces=CAP_NS)
    info = next((node for node in root.findall("cap:info", namespaces=CAP_NS)
                 if _fog_text(" ".join(node.findtext("cap:"+tag, default="", namespaces=CAP_NS)
                                       for tag in ("event","headline","description")))), None)
    if info is None:
        return None

    event = info.findtext("cap:event", default="", namespaces=CAP_NS).strip()
    severity = info.findtext("cap:severity", default="Moderate", namespaces=CAP_NS).strip()
    urgency = info.findtext("cap:urgency", default="Expected", namespaces=CAP_NS).strip()
    certainty = info.findtext("cap:certainty", default="Possible", namespaces=CAP_NS).strip()
    effective = info.findtext("cap:effective", default="", namespaces=CAP_NS).strip()
    onset = info.findtext("cap:onset", default="", namespaces=CAP_NS).strip()
    expires = info.findtext("cap:expires", default="", namespaces=CAP_NS).strip()
    headline = info.findtext("cap:headline", default="", namespaces=CAP_NS).strip()
    description = info.findtext("cap:description", default="", namespaces=CAP_NS).strip()
    instruction = info.findtext("cap:instruction", default="", namespaces=CAP_NS).strip()
    area_descs = [
        el.text.strip()
        for el in info.findall("cap:area/cap:areaDesc", namespaces=CAP_NS)
        if el.text
    ]

    if not _fog_text(event+" "+headline+" "+description):
        return None
    if not _parse_iso(expires):
        return None
    parsed_polygons = list(polygons or [])
    for poly_el in info.findall("cap:area/cap:polygon", namespaces=CAP_NS):
        if poly_el.text:
            pts: list[tuple[float, float]] = []
            for token in poly_el.text.strip().split():
                parts = token.split(",")
                if len(parts) == 2:
                    pts.append((float(parts[0]), float(parts[1])))
            if pts:
                parsed_polygons.append(pts)

    return {
        "warningId": identifier or headline[:48],
        "source": "NDMA SACHET / IMD",
        "sender": sender,
        "event": event,
        "severity": severity,
        "urgency": urgency,
        "certainty": certainty,
        "effectiveIso": (_parse_iso(onset) or _parse_iso(effective)).isoformat().replace("+00:00", "Z")
        if (_parse_iso(onset) or _parse_iso(effective))
        else effective,
        "expiresIso": _parse_iso(expires).isoformat().replace("+00:00", "Z")
        if _parse_iso(expires)
        else expires,
        "headline": headline,
        "description": description,
        "instruction": instruction,
        "areaDesc": ", ".join(area_descs),
        "polygons": parsed_polygons,
    }


def _extract_polygons_xml(poly_xml: str) -> list[list[tuple[float, float]]]:
    try:
        root = ET.fromstring(poly_xml)
    except ET.ParseError:
        return []
    polygons: list[list[tuple[float, float]]] = []
    for el in root.findall(".//{*}polygon"):
        if not el.text:
            continue
        pts: list[tuple[float, float]] = []
        for token in el.text.strip().split():
            parts = token.split(",")
            if len(parts) == 2:
                try:
                    pts.append((float(parts[0]), float(parts[1])))
                except ValueError:
                    continue
        if len(pts) >= 3:
            polygons.append(pts)
    return polygons


def match_warnings_for_route(
    warnings: list[dict[str, Any]],
    origin_label: str,
    destination_label: str,
    waypoints: list[tuple[float, float]],
    window_start_utc: datetime,
    window_end_utc: datetime,
) -> list[dict[str, Any]]:
    """Filter official warnings for temporal and geographic overlap with the planned journey."""
    route_terms: set[str] = set()
    for lbl in (origin_label, destination_label):
        city = lbl.lower().split(",")[0].strip()
        if city:
            route_terms.add(city)
            route_terms.update(CITY_REGION_ALIASES.get(city, ()))
    for key,local in {"lucknow":"लखनऊ","kanpur":"कानपुर","delhi":"दिल्ली","agra":"आगरा",
                      "jaipur":"जयपुर","chandigarh":"चंडीगढ़","varanasi":"वाराणसी"}.items():
        if key in route_terms:
            route_terms.add(local)
    if {"lucknow","kanpur"} <= route_terms:
        route_terms.update(("unnao","उन्नाव"))
    route_terms -= {"uttar pradesh", "haryana", "punjab", "rajasthan"}
    if "kanpur" in route_terms:
        route_terms.discard("west uttar pradesh")
        if "lucknow" not in route_terms:
            route_terms.discard("unnao")

    matched: list[dict[str, Any]] = []
    for w in warnings:
        eff_dt = _parse_iso(w.get("effectiveIso"))
        exp_dt = _parse_iso(w.get("expiresIso"))

        # Strict expiry check: expired warnings must never fire
        if exp_dt is None or exp_dt <= window_start_utc:
            continue
        if eff_dt is not None and eff_dt > window_end_utc:
            continue

        # Geographic overlap: polygon check first, fallback to area/headline keywords
        polygons: list[list[tuple[float, float]]] = w.get("polygons") or []
        geo_hit = False
        if polygons:
            for lat, lng in waypoints:
                if any(
                    _point_in_polygon(lat, lng, poly) 
                    for poly in polygons
                ):
                    geo_hit = True
                    break

        if not polygons:
            haystack = " ".join(
                [
                    str(w.get("areaDesc", "")),
                    str(w.get("headline", "")),
                    str(w.get("description", "")),
                ]
            ).lower()
            if any((term in haystack if not term.isascii() else re.search(r"\b"+re.escape(term)+r"\b", haystack)) for term in route_terms):
                geo_hit = True

        if geo_hit:
            # Strip heavy polygon arrays from API response payload
            clean = {k: v for k, v in w.items() if k != "polygons"}
            # Only display actual supplied alert areas. A name match has no boundary.
            clean["areasGeoJson"] = []
            for poly in polygons:
                if len(poly) < 3 or not all(-90<=a<=90 and -180<=b<=180 for a,b in poly):
                    continue
                ring = [[lon, lat] for lat,lon in poly]
                if ring[-1] != ring[0]:
                    ring.append(ring[0])
                if len(ring) >= 4:
                    clean["areasGeoJson"].append(ring)
            clean["isExpired"] = False
            matched.append(clean)

    return matched


class SachetCapWarningProvider:
    """Fetches and caches active fog/visibility CAP alerts from NDMA SACHET."""

    def __init__(
        self,
        http_client_factory: Callable[[], httpx.Client] | None = None,
        cache_ttl_seconds: int = 300,
    ) -> None:
        self._http_client_factory = http_client_factory or (
            lambda: httpx.Client(timeout=3.0, follow_redirects=True)
        )
        self.cache_ttl_seconds = cache_ttl_seconds
        self._cached_warnings: list[dict[str, Any]] = []
        self._cached_at_epoch: float = 0.0
        self._cached_status = "UNAVAILABLE"
        self._lock = Lock()
        self._details = {}
        self.check_stats = {}

    def fetch_active_fog_warnings(self) -> tuple[list[dict[str, Any]], str, str]:
        """Return (warnings, status, fetched_at_iso)."""
        with self._lock:
            return self._refresh()

    def _refresh(self):
        now_epoch = time.time()
        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        if self._cached_at_epoch and (now_epoch - self._cached_at_epoch) < (min(45,self.cache_ttl_seconds) if self._cached_status=="PARTIAL" else self.cache_ttl_seconds):
            fetched = datetime.fromtimestamp(self._cached_at_epoch, timezone.utc).isoformat()
            return self._cached_warnings, self._cached_status, fetched

        try:
            with self._http_client_factory() as client:
                rss_resp = client.get(SACHET_RSS_URL)
                rss_resp.raise_for_status()
                entries = _feed_entries(rss_resp.text)
                if not entries:
                    raise ValueError("Unrecognised or empty SACHET feed")
                fog_ids = [
                    ident
                    for ident, summary_text in entries
                    if _fog_text(summary_text)
                ]
                deadline = time.monotonic() + 7
                def fetch(ident):
                    old = self._details.get(ident)
                    if old and now_epoch-old[0] < self.cache_ttl_seconds:
                        return old
                    if time.monotonic() >= deadline:
                        return None
                    try:
                        response = client.get(SACHET_CAP_URL, params={"identifier":ident})
                        response.raise_for_status()
                        alert = parse_cap_xml(response.text)
                        if not alert:
                            return None
                        if _parse_iso(alert["expiresIso"]).timestamp() > now_epoch and not alert["polygons"] and time.monotonic()<deadline:
                            try:
                                geo = client.get(SACHET_POLYGON_URL, params={"identifier":ident})
                                geo.raise_for_status()
                                alert["polygons"] = _extract_polygons_xml(geo.text)
                            except httpx.HTTPError:
                                pass
                        return now_epoch, alert
                    except (httpx.HTTPError, ValueError, TypeError, AttributeError):
                        return None

                # Retain successful lookups across partial refreshes so later items get a turn.
                with ThreadPoolExecutor(max_workers=4) as pool:
                    results = list(pool.map(fetch, fog_ids))
                self._details = {k:v for k,v in zip(fog_ids,results) if v}
                parsed_alerts = [a for _,a in self._details.values()
                                 if _parse_iso(a["expiresIso"]).timestamp()>now_epoch]
                missing_area = sum(not a["polygons"] for a in parsed_alerts)
                partial = bool(missing_area or len(self._details)<len(fog_ids))
                self.check_stats = {"candidates":len(fog_ids),"read":len(self._details),
                                    "missingArea":missing_area}
            self._cached_warnings = parsed_alerts
            self._cached_at_epoch = now_epoch
            self._cached_status = "PARTIAL" if partial else "CACHED"
            return parsed_alerts, "PARTIAL" if partial else "LIVE", now_iso
        except Exception as exc:
            self.check_stats = {"error":type(exc).__name__}
            logger.warning("Failed to fetch NDMA SACHET CAP feed: %s", exc)
            return [], "UNAVAILABLE", now_iso
