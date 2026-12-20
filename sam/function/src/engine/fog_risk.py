"""Transparent multi-source Fog Risk & Advisory engine.

Separately tracks:
1. Model Forecast Risk (Open-Meteo hourly visibility + meteorology)
2. Fog Formation Potential (humidity, dew-point spread, calm winds, MET Norway fog fraction)
3. Official Weather Warnings (NDMA SACHET / IMD CAP v1.2)
4. Community Hazard Reports (driver-submitted corridor hazards)
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from src.engine.sampler import SampledPoint, sample_route_coordinates
from src.engine.weather_client import (
    MetNoClient,
    OpenMeteoClient,
    WeatherSnapshot,
    extract_snapshot_for_time,
)
from src.providers.warning_provider import SachetCapWarningProvider, match_warnings_for_route

IST_TZ = ZoneInfo("Asia/Kolkata")

SAFETY_DISCLAIMER = (
    "FogShield's Fog Risk Index is an informational weather-visibility estimate derived from "
    "forecast conditions and official alerts. It does not predict accident probability or "
    "guarantee safe road conditions."
)

RISK_BANDS = (
    (75, "SEVERE", "#DC2626", "Severe model risk"),
    (50, "HIGH", "#EA580C", "High model risk"),
    (25, "MODERATE", "#D97706", "Moderate model risk"),
    (0, "LOW", "#059669", "Low model risk"),
)

SEVERITY_RANK = {"LOW": 0, "MINOR": 0, "MODERATE": 1, "MEDIUM": 1, "HIGH": 2, "SEVERE": 3, "EXTREME": 3}


def classify_risk_band(score: float) -> dict[str, str]:
    """Map a 0–100 risk score to a transparent risk band and accessible hex colour."""
    for threshold, band, color, label in RISK_BANDS:
        if score >= threshold:
            return {"band": band, "color": color, "label": label}
    return {"band": "LOW", "color": "#059669", "label": "Low model risk"}


def score_visibility(visibility_m: float | None) -> tuple[float, bool]:
    """Score meteorological visibility in meters (0 = clear, 100 = near-zero visibility)."""
    if visibility_m is None:
        return 50.0, True
    v = max(0.0, float(visibility_m))
    if v <= 50.0:
        return 100.0, False
    if v <= 200.0:
        return round(75.0 + ((200.0 - v) / 150.0) * 25.0, 1), False
    if v <= 500.0:
        return round(50.0 + ((500.0 - v) / 300.0) * 25.0, 1), False
    if v <= 1000.0:
        return round(25.0 + ((1000.0 - v) / 500.0) * 25.0, 1), False
    if v <= 3000.0:
        return round(((3000.0 - v) / 2000.0) * 25.0, 1), False
    return 0.0, False


def _curve(value: float, knots: tuple) -> float:
    """Linear interpolation between fixed reference values, clamped at both ends."""
    if value <= knots[0][0]:
        return knots[0][1]
    for (x0,y0),(x1,y1) in zip(knots, knots[1:]):
        if value <= x1:
            return y0 + (y1-y0) * (value-x0)/(x1-x0)
    return knots[-1][1]


def score_persistence(
    temperature_c: float | None,
    dew_point_c: float | None,
    humidity_pct: float | None,
    wind_speed_kmh: float | None,
) -> float:
    """Prototype index. Smooth the previous steps around representative input values.

    Preserve the original maximum contributions (45/35/20) and strong wind
    deduction. The index is not a calibrated probability of observed fog.
    """
    score = 0.0
    if humidity_pct is not None:
        score += _curve(humidity_pct, ((65,0),(75,8),(85,20),(92.5,35),(97.5,45)))
    if temperature_c is not None and dew_point_c is not None:
        score += _curve(temperature_c-dew_point_c,
                        ((0.5,35),(1.5,25),(2.75,12),(4.25,0)))
    if wind_speed_kmh is not None:
        score += _curve(wind_speed_kmh, ((3,20),(9,10),(17,0),(25,-15)))
    return round(max(0.0,min(100.0,score)),1)


def classify_formation_potential(persistence_score: float | None, fog_fraction: float | None = None) -> str:
    """Classify meteorological fog formation potential strictly from moisture/wind signals."""
    effective = persistence_score or 0.0
    if fog_fraction is not None and fog_fraction >= 40.0:
        effective = max(effective, 75.0)
    elif fog_fraction is not None and fog_fraction >= 15.0:
        effective = max(effective, 50.0)

    if effective >= 70.0:
        return "HIGH"
    if effective >= 45.0:
        return "MODERATE"
    return "LOW"


def score_compound(
    weather_code: int | None,
    precipitation_mm: float | None,
    visibility_m: float | None,
) -> float:
    """Score compound fog/precipitation hazard modifiers (0–100)."""
    score = 0.0
    if weather_code in (45, 48):
        score += 75.0
    elif weather_code is not None and weather_code >= 51:
        score += 25.0

    if precipitation_mm is not None and precipitation_mm > 0.2:
        score += min(45.0, precipitation_mm * 15.0)

    if visibility_m is not None and visibility_m > 4000 and weather_code not in (45, 48):
        score = min(score, 30.0)

    return min(100.0, round(score, 1))


def compute_point_risk(snapshot: WeatherSnapshot) -> dict[str, Any]:
    """Compute transparent rule-based point risk from a WeatherSnapshot."""
    # A missing distance cannot establish low risk. Only retain a
    # weather-only estimate with explicit fog or strong formation evidence.
    evidence = score_persistence(snapshot.temperature_c, snapshot.dew_point_c,
                                 snapshot.humidity_pct, snapshot.wind_speed_kmh)
    if snapshot.data_status in ("UNAVAILABLE", "OUT_OF_RANGE", "STALE_CACHE") or (
            snapshot.visibility_m is None and snapshot.weather_code not in (45,48)
            and evidence < 70):
        return {
            "riskScore": None,
            "band": "UNKNOWN",
            "color": "#64748B",
            "label": "Forecast Unavailable",
            "dataQuality": "UNAVAILABLE" if snapshot.data_status in ("LIVE","CACHED") else snapshot.data_status,
            "fogFormationPotential": "UNKNOWN",
            "dewPointSpreadC": None,
            "components": {
                "visibilityScore": None,
                "persistenceScore": None,
                "compoundScore": None,
            },
        }

    vis_score, vis_missing = score_visibility(snapshot.visibility_m)
    pers_score = evidence
    # Extend the visibility contribution smoothly through the 1–10 km
    # range. The tail alone stays in the low band. App heuristic only.
    if not vis_missing and snapshot.visibility_m > 1000:
        vis_score = round(_curve(snapshot.visibility_m,
            ((1000,25),(3000,11),(5000,5),(10000,0))), 1)
    comp_score = score_compound(
        snapshot.weather_code,
        snapshot.precipitation_mm,
        snapshot.visibility_m,
    )

    if vis_missing:
        weighted = round(0.55 * pers_score + 0.45 * comp_score)
        quality = "ESTIMATED"
    else:
        weighted = round(0.60 * vis_score + 0.25 * pers_score + 0.15 * comp_score, 1)
        quality = "EXACT"

    # Keep explicit forecast evidence from being diluted by the weighted average.
    # These are app display thresholds, not IMD severity or probability estimates.
    signals = ["MIST"] if snapshot.mist else []
    if not vis_missing:
        # Avoid a step down at exactly 1 km. Preserve the existing visibility scale.
        weighted = max(weighted, vis_score)
    if snapshot.mist and not vis_missing and snapshot.visibility_m <= 5000:
        # Explicit mist plus reduced range warrants a caution floor.
        weighted = max(weighted, 25)
    if not vis_missing and snapshot.visibility_m < 1000:
        signals.append("REDUCED_VISIBILITY")
    if not vis_missing and snapshot.visibility_m>=1000 and any(
            v is not None and v<1000 for _,v in snapshot.visibility_hours):
        signals.append("NEARBY_LOW")
        weighted = max(weighted,25)
    if snapshot.weather_code in (45,48):
        weighted = max(weighted, 25)
        signals.append("FOG_CODE")
    # A cooling trend only qualifies together with moist, nearly saturated
    # air and light wind. Preserve the existing caution floor.
    if (snapshot.cooling and snapshot.humidity_pct is not None and snapshot.humidity_pct>=90
            and snapshot.wind_speed_kmh is not None and snapshot.wind_speed_kmh<=10
            and snapshot.temperature_c is not None and snapshot.dew_point_c is not None
            and 0<=snapshot.temperature_c-snapshot.dew_point_c<=2):
        signals.append("COOLING")
        weighted = max(weighted,25)
    if (pers_score >= 70 and snapshot.humidity_pct is not None
            and snapshot.temperature_c is not None and snapshot.dew_point_c is not None
            and snapshot.wind_speed_kmh is not None):
        weighted = max(weighted, 25)
        signals.append("MOISTURE")
    weighted = max(0, min(100, weighted))
    band_info = classify_risk_band(weighted)
    spread = (
        round(snapshot.temperature_c - snapshot.dew_point_c, 1)
        if snapshot.temperature_c is not None and snapshot.dew_point_c is not None
        else None
    )
    return {
        "riskScore": weighted,
        "signals": signals,
        "band": band_info["band"],
        "color": band_info["color"],
        "label": band_info["label"],
        "dataQuality": quality,
        "fogFormationPotential": classify_formation_potential(pers_score),
        "dewPointSpreadC": spread,
        "components": {
            "visibilityScore": vis_score if not vis_missing else None,
            "persistenceScore": pers_score,
            "compoundScore": comp_score,
        },
    }


def _apply_met(points, checks):
    """Apply independent weather evidence only at the matched checkpoint.

    25 is the existing prototype caution floor. Never substitute an airport
    distance, invent road visibility or turn missing data into a clear score.
    """
    for i, check in checks.items():
        if not isinstance(check,dict) or check.get("dataStatus") not in ("LIVE","CACHED"):
            continue
        pt = points[i]
        def field(key,lo,hi):
            v = check.get(key)
            return v if type(v) in (int,float) and lo<=v<=hi else None
        temp,dew=field("temperatureC",-100,65),field("dewPointC",-100,65)
        rh,wind=field("humidityPct",0,100),field("windSpeedKmh",0,540)
        fraction=field("fogAreaFraction",0,100)
        fog = check.get("fogSymbol") is True or (fraction is not None and fraction>=25)
        complete = None not in (temp,dew,rh,wind) and dew<=temp
        if not complete and not fog and fraction is None:
            continue
        pt["metCheck"]=check
        moist=complete and temp-dew<=1.5 and rh>=93 and wind<=9
        if not (fog or moist):
            continue
        signal="MET_FOG" if fog else "MET_MOISTURE"
        pt["signals"].append(signal)
        # For formation require ALL meteorological inputs from one forecast.
        persistence=score_persistence(temp,dew,rh,wind) if complete else None
        if not fog and persistence<70:
            continue
        if pt["dataStatus"] not in ("LIVE","CACHED") or pt["visibilityMeters"] is None:
            continue
        if pt["riskScore"] is None or pt["riskScore"]>=25:
            continue
        pt["baseRiskScore"]=pt["riskScore"]
        pt["baseRiskModel"]=pt["riskModel"]
        pt["riskAdjustment"]=signal
        pt.update(classify_risk_band(25))
        pt.update(riskScore=25, riskModel="MET Norway", dataQuality="ESTIMATED",
                  temperatureC=temp,dewPointC=dew,humidityPct=rh,windSpeedKmh=wind,
                  dewPointSpreadC=round(temp-dew,1) if complete else None,
                  weatherCode=None,precipitationMm=None,
                  fogFormationPotential=classify_formation_potential(persistence,fraction) if complete else "UNKNOWN",
                  components=dict(visibilityScore=None,persistenceScore=persistence,compoundScore=None))


def _build_segments(points_payload: list[dict[str, Any]], samples: list[SampledPoint] | None = None) -> list[dict[str, Any]]:
    segments: list[dict[str, Any]] = []
    for a, b in zip(points_payload, points_payload[1:]):
        scores = [s for s in (a["riskScore"], b["riskScore"]) if s is not None]
        if len(scores) == 2 and all(p["visibilityMeters"] is not None for p in (a,b)):
            seg_score = max(scores)
            band = classify_risk_band(seg_score)
        else:
            seg_score = None
            band = {"band": "UNKNOWN", "color": "#64748B", "label": "Forecast Unavailable"}
        segments.append(
            {
                "fromIndex": a["index"],
                "toIndex": b["index"],
                "coordinates": list(samples[b["index"]].incoming) if samples else [[a["lng"], a["lat"]], [b["lng"], b["lat"]]],
                "riskScore": seg_score,
                "band": band["band"],
                "color": band["color"],
                "minVisibilityMeters": min(
                    [v for v in (a["visibilityMeters"], b["visibilityMeters"]) if v is not None],
                    default=None,
                ),
            }
        )
    return segments


def _evaluate_points_at_offset(
    sampled_points: list[SampledPoint],
    series_by_point: list[dict[str, Any]],
    offset_hours: int,
    airports=(),
) -> list[dict[str, Any]]:
    evaluated: list[dict[str, Any]] = []
    shift = timedelta(hours=offset_hours)
    for point, series in zip(sampled_points, series_by_point):
        shifted_eta = point.eta_dt + shift
        hourly = series["hourly"]
        models = hourly.get("_models") or {"Best match":hourly}
        forecasts = {}
        for name, fields in models.items():
            sample = extract_snapshot_for_time(fields, shifted_eta, series["data_status"],
                                               series["fetched_at_iso"], name if name=="WeatherAPI.com" else "Open-Meteo "+name)
            forecasts[name] = (sample,compute_point_risk(sample))
        complete = {k:v for k,v in forecasts.items() if v[0].visibility_m is not None}
        # Never average away a low-visibility forecast. Keep the inputs of each
        # model together when calculating its risk, even if the other is drier.
        usable = complete or forecasts
        risk_model = max(usable,key=lambda k: usable[k][1]["riskScore"] or 0)
        snap,risk = usable[risk_model]
        vis_model = min(complete,key=lambda k:complete[k][0].visibility_m) if complete else risk_model
        vis_snap = usable[vis_model][0]
        risk = {**risk, "signals": sorted({signal for _,r in forecasts.values() for signal in r.get("signals",[])})}
        def category(sample):
            return sum(sample.visibility_m < limit for limit in (1000,500,200)), sample.weather_code in (45,48)
        # Retain an explicit fog forecast even if that model has no distance.
        if complete and "FOG_CODE" in risk["signals"] and risk["riskScore"] is not None and risk["riskScore"]<25:
            risk_model = next(k for k,(_,r) in forecasts.items() if "FOG_CODE" in r.get("signals",[]))
            snap = forecasts[risk_model][0]
            risk = {**forecasts[risk_model][1], **classify_risk_band(25), "riskScore":25,
                    "signals":risk["signals"], "dataQuality":"ESTIMATED"}
        if series["data_status"]=="STALE_CACHE":
            comparison = "STALE"
        elif not complete:
            comparison = "MISSING"
        elif len(complete)<2:
            comparison = "SINGLE"
        elif len({category(v[0]) for v in complete.values()})>1 or len({v[1]["band"] for v in complete.values()})>1:
            comparison = "SPLIT"
        else:
            comparison = "SAME_BAND"
        if airports:
            from .station_check import match_taf
            airport = match_taf(point, shifted_eta.timestamp(), airports)
            if airport:
                risk["airport"] = airport
                if airport["caution"]:
                    risk["signals"].append("AIRPORT_CAUTION")
        evaluated.append(
            {
                "index": point.index,
                "lat": point.lat,
                "lng": point.lng,
                "distanceKm": point.distance_km,
                "etaIso": shifted_eta.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
                "etaIst": shifted_eta.astimezone(IST_TZ).strftime("%Y-%m-%d %H:%M IST"),
                "visibilityMeters": vis_snap.visibility_m,
                "visibilityModel":vis_model if complete else None,
                "riskModel":risk_model,
                "modelCheck":comparison,
                "modelForecasts":{name:{"visibility":m.visibility_m,"score":r["riskScore"],
                                        "code":m.weather_code} for name,(m,r) in forecasts.items()},
                "visibilityHours": [{"time":t,"meters":v} for t,v in vis_snap.visibility_hours],
                "temperatureC": snap.temperature_c,
                "dewPointC": snap.dew_point_c,
                "humidityPct": snap.humidity_pct,
                "windSpeedKmh": snap.wind_speed_kmh,
                "precipitationMm": snap.precipitation_mm,
                "weatherCode": snap.weather_code,
                "forecastHourIso": snap.forecast_hour_iso,
                "dataStatus": snap.data_status,
                "fetchedAtIso": snap.fetched_at_iso,
                "sourceName": snap.source_name,
                **risk,
            }
        )
    return evaluated


def _summarize_evaluated_points(
    points: list[dict[str, Any]],
    official_warnings: list[dict[str, Any]] | None = None,
    warning_status: str = "UNAVAILABLE",
    warning_fetched_at: str | None = None,
    secondary_metno: dict[str, Any] | None = None,
    community_hazards: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    official_warnings = official_warnings or []
    community_hazards = [h for h in community_hazards or [] if not h.get("isMockData")]
    valid_scores = [p["riskScore"] for p in points if p["riskScore"] is not None]
    valid_vis = [p["visibilityMeters"] for p in points
                 if p["visibilityMeters"] is not None and p.get("dataStatus") in ("LIVE","CACHED")]
    statuses = {p["dataStatus"] for p in points}

    met_fog_fraction = secondary_metno.get("fogAreaFraction") if secondary_metno else None
    met_status = secondary_metno.get("dataStatus", "UNAVAILABLE") if secondary_metno else "UNAVAILABLE"

    incomplete = (len(valid_scores) != len(points) or len(valid_vis) != len(points)
                  or not statuses.issubset({"LIVE", "CACHED"}))
    providers = {"WeatherAPI.com" if p.get("visibilityModel") == "WeatherAPI.com" else "Open-Meteo"
                 for p in points if p.get("visibilityMeters") is not None}
    sources_used = [
        {
            "name": " + ".join(sorted(providers)) or "Open-Meteo",
            "role": "Primary Hourly NWP",
            "status": (
                "STALE_CACHE"
                if "STALE_CACHE" in statuses
                else "CACHED"
                if "CACHED" in statuses
                else "OUT_OF_RANGE"
                if "OUT_OF_RANGE" in statuses
                else "UNAVAILABLE"
                if not valid_scores
                else "LIVE"
            ),
            "fetchedAtIso": points[0]["fetchedAtIso"] if points else None,
        },
        {
            "name": "NDMA SACHET / IMD",
            "role": "Official Weather Warnings (CAP v1.2)",
            "status": warning_status,
            "fetchedAtIso": warning_fetched_at,
        },
    ]
    if secondary_metno:
        sources_used.append(
            {
                "name": "MET Norway",
                "role": "Midpoint weather check",
                "status": met_status,
                "fetchedAtIso": secondary_metno.get("fetchedAtIso"),
            }
        )

    if incomplete and valid_scores and "STALE_CACHE" not in statuses:
        sources_used[0]["status"] = "PARTIAL"
    if not valid_scores:
        overall_status = "OUT_OF_RANGE" if "OUT_OF_RANGE" in statuses else "UNAVAILABLE"
        return {
            "peakRiskScore": None,
            "averageRiskScore": None,
            "band": "UNKNOWN",
            "color": "#64748B",
            "label": "Forecast Unavailable",
            "minVisibilityMeters": None,
            "worstPointIndex": None,
            "dataStatus": overall_status,
            "lastUpdatedIso": points[0]["fetchedAtIso"] if points else None,
            "fogFormationPotential": "UNKNOWN",
            "officialWarningActive": bool(official_warnings),
            "officialWarnings": official_warnings,
            "warningStatus": warning_status,
            "communityHazardsCount": len(community_hazards),
            "forecastAgreement": "CONFLICTING_OFFICIAL_WARNING" if official_warnings else "UNAVAILABLE",
            "advisoryStatus": "WARNING_ACTIVE" if official_warnings else "DATA_UNAVAILABLE",
            "canShowAllClear": False,
            "secondaryForecast": secondary_metno,
            "sourcesUsed": sources_used,
            "factors": ["Weather forecast data is unavailable for the selected departure window."],
        }

    peak_score = max(valid_scores)
    avg_score = round(sum(valid_scores) / len(valid_scores))
    band_info = classify_risk_band(peak_score)
    worst_point = max(
        (p for p in points if p["riskScore"] is not None),
        key=lambda p: p["riskScore"],
    )
    min_vis = min(valid_vis) if valid_vis else None
    max_pers = max(
        (p["components"]["persistenceScore"] or 0.0 for p in points),
        default=0.0,
    )
    formation_potential = classify_formation_potential(max_pers, fog_fraction=met_fog_fraction)

    # Community fog reports check
    dense_community_fog = [
        h for h in community_hazards
        if h.get("hazardType") in ("DENSE_FOG", "LOW_VISIBILITY_INCIDENT")
    ]

    # Determine Forecast Agreement & Advisory Guard (never show unqualified all-clear on conflict)
    has_warning = len(official_warnings) > 0
    secondary_fog_signal = met_fog_fraction is not None and float(met_fog_fraction) >= 25.0
    external = any(set(p.get("signals",[])) & {"AIRPORT_CAUTION","MET_FOG","MET_MOISTURE"} for p in points)
    if has_warning:
        agreement = "CONFLICTING_OFFICIAL_WARNING"
        advisory_status = "WARNING_ACTIVE"
        can_all_clear = False
    elif (external or secondary_fog_signal or dense_community_fog) and band_info["band"] in ("LOW","MODERATE"):
        agreement = "CONFLICTING_SOURCES"
        advisory_status = "CAUTION_MIXED_SIGNALS"
        can_all_clear = False
    elif formation_potential in ("MODERATE", "HIGH") and band_info["band"] == "LOW":
        agreement = "MOISTURE_CAUTION"
        advisory_status = "CAUTION_MIXED_SIGNALS"
        can_all_clear = False
    elif any(p.get("signals") for p in points):
        agreement = "MODEL_SIGNAL"
        advisory_status = "FORECAST_CAUTION"
        can_all_clear = False
    elif band_info["band"] in ("HIGH", "SEVERE"):
        agreement = "AGREED"
        advisory_status = f"{band_info['band']}_RISK"
        can_all_clear = False
    else:
        agreement = "PARTIAL_DATA" if "STALE_CACHE" in statuses else "AGREED"
        advisory_status = "CAUTION_MIXED_SIGNALS" if has_warning else "CLEAR"
        can_all_clear = not has_warning and "STALE_CACHE" not in statuses

    if incomplete or warning_status not in ("LIVE", "CACHED") or met_status not in ("LIVE", "CACHED") or met_fog_fraction is None:
        can_all_clear = False
        if agreement == "AGREED":
            agreement = "PARTIAL_DATA"
        if advisory_status == "CLEAR":
            advisory_status = "DATA_INCOMPLETE"
    comparison = {key:sum(p.get("modelCheck")==key for p in points)
                  for key in ("SINGLE","MISSING","STALE","SPLIT","SAME_BAND")}
    if comparison["SPLIT"] or comparison["SINGLE"]:
        can_all_clear = False
        if not has_warning and agreement not in ("CONFLICTING_SOURCES","MOISTURE_CAUTION"):
            agreement = "MODEL_DISAGREEMENT" if comparison["SPLIT"] else "PARTIAL_DATA"
            advisory_status = "CAUTION_MIXED_SIGNALS"
    factors: list[str] = []
    if any(p.get("riskAdjustment") for p in points):
        factors.append("MET Norway indicated fog or strong formation conditions at the checkpoint. The minimum caution score is 25.")
    fog_points = [p for p in points if "FOG_CODE" in p.get("signals",[])]
    if any("MIST" in p.get("signals",[]) for p in points):
        factors.append("Mist forecast near arrival. Mist can reduce visibility without dense fog.")
    if any("COOLING" in p.get("signals",[]) for p in points):
        factors.append("Cooling toward the dew point with high humidity and light wind raises formation potential.")
    if any("AIRPORT_CAUTION" in p.get("signals",[]) for p in points):
        factors.append("Nearby airport forecast includes fog or visibility under 1 km. Local conditions may differ.")
    if fog_points:
        factors.append(f"The forecast indicates fog in an hour at or around arrival at {len(fog_points)} checkpoints.")
    if any("MOISTURE" in p.get("signals",[]) for p in points):
        factors.append("Humidity, dew point and wind favour fog at some checkpoints. Actual visibility may differ.")
    if any("REDUCED_VISIBILITY" in p.get("signals",[]) for p in points):
        factors.append("Forecast visibility falls below 1 km. Fog is one possible cause.")
    if min_vis is not None:
        min_point = next(p for p in points if p["visibilityMeters"] == min_vis and p.get("dataStatus") in ("LIVE","CACHED"))
        factors.append(
            f"Minimum forecast visibility: {int(round(min_vis))} m at km {min_point['distanceKm']}"
        )
    if worst_point["humidityPct"] is not None and worst_point["humidityPct"] >= 80 and worst_point["dewPointSpreadC"] is not None:
        factors.append(
            f"Relative humidity {int(round(worst_point['humidityPct']))}% with "
            f"{worst_point['dewPointSpreadC']}°C dew-point spread"
        )
    if worst_point["windSpeedKmh"] is not None and worst_point["windSpeedKmh"] <= 10.0:
        factors.append(f"Light winds ({worst_point['windSpeedKmh']} km/h) limit fog dispersion")
    if met_fog_fraction is not None and float(met_fog_fraction) > 0:
        factors.append(f"MET Norway reports {met_fog_fraction}% near-surface fog area fraction")
    if has_warning:
        factors.append(
            f"Active official advisory ({official_warnings[0].get('event', 'Fog Warning')}) "
            f"from {official_warnings[0].get('source', 'IMD / NDMA SACHET')} overlaps this corridor"
        )
    if dense_community_fog:
        factors.append(
            f"{len(dense_community_fog)} active community fog/low-visibility hazard report(s) along route"
        )
    if any(p["dataQuality"] == "ESTIMATED" for p in points):
        factors.append(
            "Some model inputs were incomplete. A risk estimate cannot establish visibility."
        )

    if "STALE_CACHE" in statuses:
        overall_status = "STALE_CACHE"
        factors.append("Using recently cached weather data due to upstream API delay")
    elif incomplete:
        overall_status = "PARTIAL"
    elif "CACHED" in statuses:
        overall_status = "CACHED"
    else:
        overall_status = "LIVE"

    return {
        "modelCounts": comparison,
        "peakRiskScore": peak_score,
        "averageRiskScore": avg_score,
        "band": band_info["band"],
        "color": band_info["color"],
        "label": band_info["label"],
        "minVisibilityMeters": round(min_vis) if min_vis is not None else None,
        "worstPointIndex": worst_point["index"],
        "dataStatus": overall_status,
        "lastUpdatedIso": worst_point["fetchedAtIso"],
        "fogFormationPotential": formation_potential,
        "officialWarningActive": has_warning,
        "officialWarnings": official_warnings,
        "warningStatus": warning_status,
        "communityHazardsCount": len(community_hazards),
        "forecastAgreement": agreement,
        "advisoryStatus": advisory_status,
        "canShowAllClear": can_all_clear,
        "secondaryForecast": secondary_metno,
        "sourcesUsed": sources_used,
        "factors": factors,
    }


def route_checks(points, limit=32):
    """Use actual sample positions, prioritising both ends, then the widest gaps."""
    if not points:
        return []
    order=[0]
    if len(points)>1:
        order.append(len(points)-1)
    gaps=[(0,len(points)-1)]
    while gaps and len(order)<limit:
        a,b=max(gaps,key=lambda x:x[1]-x[0])
        gaps.remove((a,b))
        if b-a<2:
            break
        i=(a+b+1)//2
        order.append(i)
        gaps.extend([(a,i),(i,b)])
    return [points[i] for i in order]

def analyze_routes(
    routes: list[dict[str, Any]],
    departure_dt: datetime,
    weather_client: OpenMeteoClient,
    departure_offsets: tuple[int, ...] = (-2, -1, 0, 1, 2, 3, 4),
    origin_label: str = "",
    destination_label: str = "",
    warning_provider: SachetCapWarningProvider | None = None,
    met_no_client: MetNoClient | None = None,
    community_hazards: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Analyze primary and alternative routes with multi-source meteorological & warning checks."""
    utc_dep = (
        departure_dt.astimezone(timezone.utc)
        if departure_dt.tzinfo
        else departure_dt.replace(tzinfo=timezone.utc)
    )
    now_utc = datetime.now(timezone.utc)

    # Fetch official IMD/SACHET warnings once per request
    all_warnings: list[dict[str, Any]] = []
    warning_status = "UNAVAILABLE"
    warning_fetched_at = None
    analyzed_routes: list[dict[str, Any]] = []
    primary_departure_windows: list[dict[str, Any]] = []

    station_jobs = vars(weather_client).get("station_jobs") if hasattr(weather_client,"__dict__") else None
    if station_jobs:
        from . import station_check
    for route_idx, route in enumerate(routes):
        sampled = route.get("railSamples") or sample_route_coordinates(
            coordinates=route["coordinates"],
            edge_seconds=route.get("edgeSeconds"),
            total_duration_minutes=float(route["durationMinutes"]),
            departure_dt=utc_dep,
            declared_distance_km=float(route["distanceKm"]) if route.get("distanceKm") else None,
        )
        coords_for_api = [(p.lat, p.lng) for p in sampled]
        min_eta = sampled[0].eta_dt + timedelta(hours=min(departure_offsets))
        max_eta = sampled[-1].eta_dt + timedelta(hours=max(departure_offsets))

        # Each route keeps its own time span. Check warnings once per journey.
        from concurrent.futures import ThreadPoolExecutor
        mid_point = sampled[len(sampled) // 2]
        def met_at(p):
            try:
                check=met_no_client.fetch_point_forecast(p.lat,p.lng,p.eta_dt)
                if isinstance(check,dict):
                    return check
            except (ValueError,TypeError,KeyError,IndexError,AttributeError,OverflowError):
                return None
        import time
        detailed = bool(station_jobs) and isinstance(met_no_client,MetNoClient)
        if detailed:
            met_no_client.route_deadline=time.monotonic()+3.5
        with ThreadPoolExecutor(max_workers=9 if detailed else 4) as pool:
            warnings_job = (pool.submit(warning_provider.fetch_active_fog_warnings)
                            if route_idx == 0 and warning_provider is not None else None)
            anchors = route_checks(sampled) if detailed else ((mid_point,sampled[0],sampled[-1]) if station_jobs else (mid_point,))
            met_jobs = {p.index:pool.submit(met_at,p) for p in anchors} if met_no_client is not None else {}
            if callable(getattr(type(weather_client),"fetch_route_series",None)):
                series=weather_client.fetch_route_series(sampled, min_eta, max_eta)
            else:
                series = weather_client.fetch_hourly_series(
                    coordinates=coords_for_api, start_dt=min_eta, end_dt=max_eta)
                if hasattr(weather_client, "fill_missing_visibility"):
                    weather_client.fill_missing_visibility(series, sampled)
            checks = {i:job.result() for i,job in met_jobs.items()}
            secondary_metno = checks.get(mid_point.index)
            if warnings_job:
                all_warnings, warning_status, warning_fetched_at = warnings_job.result()

        matched_warnings = (
            match_warnings_for_route(
                warnings=all_warnings,
                origin_label=origin_label,
                destination_label=destination_label,
                waypoints=coords_for_api,
                window_start_utc=sampled[0].eta_dt,
                window_end_utc=sampled[-1].eta_dt,
            )
            if all_warnings
            else []
        )

        airports = []
        if station_jobs:
            taf,obs = station_check.ready(station_jobs)
            now = datetime.now(timezone.utc).timestamp()
            airports = station_check.stations(taf,"taf",now)
        evaluated_points = _evaluate_points_at_offset(sampled, series, offset_hours=0,airports=airports)
        _apply_met(evaluated_points, checks)
        # Only attach a warning to a point when the alert covers both location and ETA.
        # A text-only regional alert remains a route-level advisory.
        from src.providers.warning_provider import _parse_iso, _point_in_polygon
        for pt, sample in zip(evaluated_points, sampled):
            pt["warningAtEta"] = any(
                (_parse_iso(w.get("effectiveIso")) or sample.eta_dt) <= sample.eta_dt
                < _parse_iso(w["expiresIso"]) and any(
                    _point_in_polygon(sample.lat,sample.lng,[(lat,lon) for lon,lat in ring])
                    for ring in w.get("areasGeoJson",[]))
                for w in matched_warnings)

        summary = _summarize_evaluated_points(
            evaluated_points,
            official_warnings=matched_warnings,
            warning_status=warning_status,
            warning_fetched_at=warning_fetched_at,
            secondary_metno=secondary_metno,
            community_hazards=community_hazards,
        )
        if station_jobs:
            summary["airportFeed"] = "UNAVAILABLE" if taf is None else "CHECKED"
            if not route.get("isMockRoute"):
                summary["verification"] = station_check.audit(evaluated_points,station_check.stations(obs,"metar",now),now)
        summary["weatherChecks"]=sum("metCheck" in p for p in evaluated_points)
        summary["visibilityChecks"]=len([p for p in evaluated_points if p.get("dataStatus") in ("LIVE","CACHED") and p.get("visibilityMeters") is not None])
        # Reuse the loaded series for other dates.
        if station_jobs and isinstance(met_no_client,MetNoClient):
            def outlook_for(delta):
                values=[]
                for anchor in anchors:
                    try:
                        values.append(met_no_client.outlook(anchor.lat,anchor.lng,anchor.eta_dt+delta))
                    except (KeyError,TypeError,ValueError,IndexError,AttributeError,OverflowError):
                        values.append(None)
                # Supplement the coarse check with time-matched forecasts already loaded.
                daily = evaluated_points if not delta else _evaluate_points_at_offset(
                    sampled, series, offset_hours=24*delta.days)
                fresh = [p for p in daily if p.get("dataStatus") in ("LIVE","CACHED")]
                if any((p.get("riskScore") or 0)>=25 or (p.get("airport") or {}).get("caution")
                       or "FOG_CODE" in p.get("signals",[]) or p.get("warningAtEta") for p in fresh):
                    return "POSSIBLE"
                if not any(values) and len(fresh)==len(sampled) and all(
                        p.get("visibilityMeters") is not None and p.get("riskScore") is not None for p in fresh):
                    return "WEAK"
                if "POSSIBLE" in values:
                    return "POSSIBLE"
                if values and all(v=="WEAK" for v in values):
                    return "WEAK"
                return "UNCERTAIN" if any(values) else "MISSING"
            summary["outlook"]=outlook_for(timedelta())
            start=utc_dep.astimezone(IST_TZ)
            today=now_utc.astimezone(IST_TZ).date()
            summary["early"]=(start.date()-today).days>=3
            summary["days"]=[]
            for n in range(1,6):
                date=today+timedelta(days=n)
                delta=date-start.date()
                summary["days"].append(dict(date=str(date),outlook=outlook_for(delta),
                    departureIso=(utc_dep+delta).isoformat()))
        stats = getattr(warning_provider, "check_stats", None)
        if isinstance(stats,dict):
            summary["warningCheck"] = stats
        segments = _build_segments(evaluated_points, samples=sampled)

        analyzed_routes.append(
            {
                "routeId": route["routeId"],
                "name": route["name"],
                "isPrimary": route.get("isPrimary", route_idx == 0),
                "isMockRoute": route.get("isMockRoute", False),
                "distanceKm": route["distanceKm"],
                "durationMinutes": route["durationMinutes"],
                "geometry": [[lng, lat] for lat, lng in route["coordinates"]],
                "summary": summary,
                "points": evaluated_points,
                "segments": segments,
            }
        )

        if route_idx == 0 and not route.get("railSamples") and route.get("isPrimary",True):
            for offset in departure_offsets:
                candidate_dep = utc_dep + timedelta(hours=offset)
                if offset != 0 and candidate_dep < now_utc - timedelta(minutes=30):
                    continue
                shifted_pts = evaluated_points if offset == 0 else _evaluate_points_at_offset(sampled, series, offset_hours=offset, airports=airports)
                if offset and isinstance(met_no_client,MetNoClient):
                    slot_checks = {}
                    for anchor in anchors:
                        try:
                            slot_checks[anchor.index] = met_no_client.window_check(
                                anchor.lat,anchor.lng,anchor.eta_dt+timedelta(hours=offset))
                        except (ValueError,TypeError,KeyError,IndexError,AttributeError,OverflowError):
                            continue
                    _apply_met(shifted_pts,slot_checks)
                shifted_warnings = (
                    match_warnings_for_route(
                        warnings=all_warnings,
                        origin_label=origin_label,
                        destination_label=destination_label,
                        waypoints=coords_for_api,
                        window_start_utc=shifted_pts[0]["etaIso"]
                        and datetime.fromisoformat(shifted_pts[0]["etaIso"].replace("Z", "+00:00")),
                        window_end_utc=datetime.fromisoformat(shifted_pts[-1]["etaIso"].replace("Z", "+00:00")),
                    )
                    if all_warnings
                    else []
                )
                shifted_summary = _summarize_evaluated_points(
                    shifted_pts,
                    official_warnings=shifted_warnings,
                    warning_status=warning_status,
                )
                primary_departure_windows.append(
                    {
                        "metAdjusted": any(p.get("riskAdjustment") for p in shifted_pts),
                        "modelsConsistent": all(p.get("modelCheck")=="SAME_BAND" and not p.get("signals") for p in shifted_pts),
                        "offsetHours": offset,
                        "departureIso": candidate_dep.isoformat().replace("+00:00", "Z"),
                        "departureIst": candidate_dep.astimezone(IST_TZ).strftime("%H:%M IST"),
                        "isSelected": offset == 0,
                        "peakRiskScore": shifted_summary["peakRiskScore"],
                        "averageRiskScore": shifted_summary["averageRiskScore"],
                        "band": shifted_summary["band"],
                        "color": shifted_summary["color"],
                        "minVisibilityMeters": shifted_summary["minVisibilityMeters"],
                        "officialWarningActive": bool(shifted_warnings),
                        "warningStatus": warning_status,
                        "dataStatus": shifted_summary["dataStatus"],
                    }
                )

    recommended_window = None
    valid_windows = [w for w in primary_departure_windows if w["peakRiskScore"] is not None
                     and w["dataStatus"] in ("LIVE", "CACHED")
                     and not w["officialWarningActive"]
                     and (warning_provider is None or warning_status in ("LIVE","CACHED"))
                     and (warning_provider is None or (w["peakRiskScore"] < 25 and w["modelsConsistent"]))
                     and datetime.fromisoformat(w["departureIso"].replace("Z", "+00:00")) >= now_utc]
    if valid_windows:
        recommended_window = min(
            valid_windows,
            key=lambda w: (
                1 if w.get("officialWarningActive") else 0,
                w["peakRiskScore"],
                -(w["minVisibilityMeters"] or 0),
                abs(w["offsetHours"]),
            ),
        )

    return {
        "departureIso": utc_dep.isoformat().replace("+00:00", "Z"),
        "departureIst": utc_dep.astimezone(IST_TZ).strftime("%Y-%m-%d %H:%M IST"),
        "timezone": "Asia/Kolkata",
        "routes": analyzed_routes,
        "departureComparison": primary_departure_windows,
        "recommendedDeparture": recommended_window,
        "disclaimer": SAFETY_DISCLAIMER,
    }
