"""Route coordinate sampling and arrival time (ETA) interpolation."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass(frozen=True)
class SampledPoint:
    """An intermediate route coordinate with distance and interpolated arrival time."""

    index: int
    lat: float
    lng: float
    distance_km: float
    eta_dt: datetime
    incoming: tuple = ()

    @property
    def eta_iso(self) -> str:
        return self.eta_dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate great-circle distance between two (lat, lng) points in kilometers."""
    radius_km = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * radius_km * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def sample_route_coordinates(
    coordinates: list[tuple[float, float]],
    total_duration_minutes: float,
    departure_dt: datetime,
    interval_km: float = 8.0,
    min_points: int = 5,
    max_points: int = 96,
    declared_distance_km: float | None = None,
    edge_seconds: list[float] | None = None,
) -> list[SampledPoint]:
    """Sample representative points along a route and compute ETA at each point.

    When declared_distance_km is provided, waypoint distances are scaled proportionally
    so endpoint distances stay consistent with the route's road distance.
    """
    if not coordinates:
        raise ValueError("Route coordinates cannot be empty.")

    utc_dep = (
        departure_dt.astimezone(timezone.utc)
        if departure_dt.tzinfo
        else departure_dt.replace(tzinfo=timezone.utc)
    )

    total_raw_km = sum(
        haversine_km(a[0], a[1], b[0], b[1]) for a, b in zip(coordinates, coordinates[1:])
    )
    if total_raw_km <= 0.05:
        return [
            SampledPoint(
                index=0,
                lat=coordinates[0][0],
                lng=coordinates[0][1],
                distance_km=0.0,
                eta_dt=utc_dep,
            )
        ]

    # Keep original road bends between forecast samples. Use road travel times
    # when available, otherwise interpolate the provider's journey duration.
    display = declared_distance_km or total_raw_km
    count = min(max_points, max(min_points, math.ceil(display / interval_km) + 1))
    distances = [0.0]
    for a, b in zip(coordinates, coordinates[1:]):
        distances.append(distances[-1] + haversine_km(*a, *b))
    times = distances
    if (edge_seconds and len(edge_seconds) == len(coordinates)-1
            and all(math.isfinite(t) and t >= 0 for t in edge_seconds) and sum(edge_seconds)>0):
        times = [0.0]
        for seconds in edge_seconds:
            times.append(times[-1] + seconds)
    samples = []
    edge = 0
    previous = 0
    for i in range(count):
        fraction = i / (count - 1)
        target = fraction * distances[-1]
        while edge < len(coordinates)-2 and distances[edge+1] <= target:
            edge += 1
        a,b = coordinates[edge:edge+2]
        length = distances[edge+1] - distances[edge]
        part = (target-distances[edge])/length if length else 1.0
        lat,lng = (x+(y-x)*part for x,y in zip(a,b))
        progress = (times[edge]+part*(times[edge+1]-times[edge]))/times[-1]
        if i == 0 or i == count-1:
            lat,lng = coordinates[0 if i == 0 else -1]
            progress = fraction
        incoming = ()
        if samples:
            incoming = ((samples[-1].lng,samples[-1].lat),
                        *((lon,la) for la,lon in coordinates[previous+1:edge+1]),
                        (lng,lat))
        samples.append(SampledPoint(i,lat,lng,round(fraction*display,1),
            utc_dep+timedelta(minutes=total_duration_minutes*progress),incoming))
        previous = edge
    return samples
