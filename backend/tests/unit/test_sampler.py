"""Unit tests for route coordinate sampling and ETA interpolation."""

from __future__ import annotations

from datetime import datetime, timezone

from src.engine.sampler import haversine_km, sample_route_coordinates


def test_haversine_delhi_to_agra_approx():
    dist = haversine_km(28.6139, 77.2090, 27.1767, 78.0081)
    assert 170.0 < dist < 190.0


def test_sample_route_preserves_endpoints_and_monotonic_eta():
    dep = datetime(2026, 12, 18, 1, 0, tzinfo=timezone.utc)
    coords = [(28.6139, 77.2090), (28.0, 77.6), (27.1767, 78.0081)]
    points = sample_route_coordinates(coords, total_duration_minutes=180.0, departure_dt=dep)

    assert len(points) >= 5
    assert points[0].lat == 28.6139
    assert points[0].eta_dt == dep
    assert points[-1].lat == 27.1767
    assert int((points[-1].eta_dt - dep).total_seconds()) == 180 * 60
    assert all(b.distance_km >= a.distance_km for a, b in zip(points, points[1:]))
