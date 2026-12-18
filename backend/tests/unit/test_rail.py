from datetime import date, datetime, timedelta
import json
from unittest.mock import Mock
import pytest
from src.engine.rail import train_route, IST
from src.handlers.analyze_route import lambda_handler


@pytest.mark.parametrize("number,first,last,minutes",[
    ("12033","CNB","NDLS",320),("12034","NDLS","CNB",310),
    ("12003","CNB","NDLS",332),("12004","NDLS","CNB",313)])
def test_schedule(number, first, last, minutes):
    r = train_route(number,date(2026,12,18))
    assert r["durationMinutes"]==minutes
    assert r["stations"][0]["code"]==first and r["stations"][-1]["code"]==last
    pts = r["railSamples"]
    assert pts[-1].distance_km==439
    for st in r["stations"]:
        pt = pts[st["index"]]
        assert pt.eta_dt.astimezone(IST).strftime("%H:%M") == (st["arrival"] or st["departure"])
    assert all(a.eta_dt<b.eta_dt and 0<b.distance_km-a.distance_km<8.01 for a,b in zip(pts,pts[1:]))


def test_sunday():
    with pytest.raises(ValueError):
        train_route("12033",date(2026,12,20))


def test_train_api(monkeypatch):
    monkeypatch.setenv("FOGSHIELD_OSRM_URL","https://unused.invalid")
    weather, met, warn = Mock(),Mock(),Mock()
    met.fetch_point_forecast.return_value=None
    warn.fetch_active_fog_warnings.return_value=([],"PARTIAL",None)
    def forecast(coordinates,start_dt,end_dt):
        times=[(start_dt+timedelta(hours=i)).isoformat() for i in range(9)]
        return [dict(data_status="LIVE",fetched_at_iso=start_dt.isoformat(),hourly={
            "time":times,"visibility":[4000+i]*9,"relative_humidity_2m":[85]*9,
            "temperature_2m":[10]*9,"dew_point_2m":[8]*9,"wind_speed_10m":[5]*9,
            "precipitation":[0]*9,"weather_code":[0]*9}) for i in range(len(coordinates))]
    weather.fetch_hourly_series.side_effect=forecast
    day=datetime.now(IST).date()+timedelta(days=1)
    if day.weekday()==6:
        day+=timedelta(days=1)
    res=lambda_handler({"body":{"mode":"train","from":"CNB","date":str(day)}},
        weather_client=weather,met_no_client=met,warning_provider=warn)
    assert res["statusCode"]==200,res
    routes=json.loads(res["body"])["routes"]
    assert len(routes)==2
    assert routes[0]["points"][routes[0]["stations"][1]["index"]]["etaIst"].endswith("07:19 IST")
    assert routes[0]["points"][0]["visibilityMeters"]==4000
    assert len(routes[0]["segments"])==len(routes[0]["points"])-1
