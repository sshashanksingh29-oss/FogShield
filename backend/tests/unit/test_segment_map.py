from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import httpx
import pytest
import respx

from src.engine.fog_risk import analyze_routes
from src.engine.sampler import sample_route_coordinates
from src.engine.weather_client import _grid_key
from src.providers.geo_provider import get_geo_provider


def test_jaipur_chandigarh_sampling():
    dep = datetime.now(timezone.utc)
    pts = sample_route_coordinates([(26.9124,75.7873),(30.7333,76.7794)],480,dep,
                                   declared_distance_km=504)
    assert len(pts) == 64
    assert all(b.distance_km-a.distance_km == 8 for a,b in zip(pts,pts[1:]))
    assert pts[-1].eta_dt == dep+timedelta(hours=8)
    assert _grid_key(26.91,75.79) != _grid_key(26.94,75.79)


@pytest.mark.parametrize("vis,expected",[
    ([5400,4800,70,4700,4900],["LOW","SEVERE","SEVERE","LOW"]),
    ([5400]*5,["LOW"]*4),
    ([5400,4800,None,4700,4900],["LOW","UNKNOWN","UNKNOWN","LOW"]),
])
def test_incomplete_warning_feed_keeps_local_model_colours(vis,expected):
    dep = datetime.now(timezone.utc).replace(minute=0,second=0,microsecond=0)+timedelta(hours=1)
    client = Mock()
    series = []
    for v in vis:
        dense = v == 70
        hourly = {"time":[dep.isoformat(),(dep+timedelta(hours=1)).isoformat()],
                  "visibility":[v]*2, "relative_humidity_2m":[99 if dense else 50]*2,
                  "temperature_2m":[10]*2, "dew_point_2m":[10 if dense else 1]*2,
                  "wind_speed_10m":[1 if dense else 18]*2,"weather_code":[45 if dense else 0]*2,
                  "precipitation":[0]*2}
        series.append(dict(hourly=hourly,data_status='LIVE',fetched_at_iso=dep.isoformat()))
    client.fetch_hourly_series.return_value = series
    route=dict(routeId="r",name="test",coordinates=[(26,75),(26.2,75)],distanceKm=32,durationMinutes=60)
    result = analyze_routes([route],dep,client,departure_offsets=(0,))["routes"][0]
    assert not result["summary"]["canShowAllClear"]
    assert [s["band"] for s in result["segments"]] == expected
    assert result["segments"][0]["color"] == "#059669"


def test_routing_with_bends_and_variable_speed(monkeypatch):
    monkeypatch.setenv("FOGSHIELD_OSRM_URL","https://routing.test")
    payload = {"code":"Ok","routes":[{"distance":32000,"duration":600,
        "geometry":{"coordinates":[[75,26],[75,26.01],[75,26.1],[75.1,26.1]]},
        "legs":[{"annotation":{"duration":[100,400,100]}}]}]}
    with respx.mock() as mock:
        mock.get(host="routing.test").mock(return_value=httpx.Response(200,json=payload))
        r = get_geo_provider().calculate_routes(dict(lat=26,lng=75),dict(lat=26.1,lng=75.1))[0]
    assert not r["isMockRoute"]
    dep = datetime.now(timezone.utc)
    pts = sample_route_coordinates(r["coordinates"],r["durationMinutes"],dep,
         declared_distance_km=r["distanceKm"],edge_seconds=r["edgeSeconds"])
    assert (75,26.01) in pts[1].incoming
    # The midpoint falls on the northbound edge before the bend.
    expected = 100 + 400 * (pts[2].lat - 26.01) / 0.09
    assert (pts[2].eta_dt-dep).total_seconds() == pytest.approx(expected)
    assert pts[-1].eta_dt == dep+timedelta(minutes=10)


def test_no_silent_mock_when_roads_unavailable(monkeypatch):
    monkeypatch.setenv("FOGSHIELD_OSRM_URL","https://routing.test")
    with respx.mock() as mock:
        mock.get(host="routing.test").mock(return_value=httpx.Response(503))
        with pytest.raises(ValueError,match="Road routing unavailable"):
            get_geo_provider().calculate_routes(dict(lat=26,lng=75),dict(lat=27,lng=76))


def test_alert_overlay_has_closed_longitude_first_polygon():
    from src.providers.warning_provider import match_warnings_for_route
    dep = datetime.now(timezone.utc)
    alert = {"expiresIso":(dep+timedelta(hours=1)).isoformat(),
             "polygons":[[(26,75),(27,75),(27,76),(26,76)]]}
    matched = match_warnings_for_route([alert],"Jaipur","Chandigarh",[(26.5,75.5)],
                                       dep,dep+timedelta(hours=2))
    assert matched[0]["areasGeoJson"][0] == [[75,26],[75,27],[76,27],[76,26],[75,26]]
