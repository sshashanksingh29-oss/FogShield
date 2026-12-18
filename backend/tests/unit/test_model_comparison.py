from datetime import datetime, timezone,timedelta
import httpx
import pytest
from src.engine.fog_risk import _evaluate_points_at_offset, _summarize_evaluated_points
from src.engine.sampler import SampledPoint
from src.engine.weather_client import split_models,OpenMeteoClient
from src.providers.dynamo_repo import LocalWeatherCache

def at_eta(a,b,code=0,status="LIVE"):
    eta=datetime.fromisoformat('2026-12-20T04:00:00+05:30')
    fields={"time":["2026-12-19T22:00","2026-12-19T23:00"],
            "visibility_gfs_global":[a,a], "visibility_ecmwf_ifs":[b,b],
            "weather_code_gfs_global":[0,0],"weather_code_ecmwf_ifs":[code,code]}
    series=dict(hourly=split_models({"hourly":fields}),data_status=status,fetched_at_iso="x")
    return _evaluate_points_at_offset([SampledPoint(0,26,80,0,eta)],[series],0)[0]

@pytest.mark.parametrize('a,b',[(90,5500),(5500,90)])
def test_severe_is_not_averaged_away(a,b):
    p=at_eta(a,b)
    assert p["visibilityMeters"]==90 and p["band"]=="SEVERE"
    assert p["modelCheck"]=="SPLIT"
    s=_summarize_evaluated_points([p],warning_status="LIVE")
    assert not s["canShowAllClear"] and s["modelCounts"]["SPLIT"]==1

def test_separate_visibility_and_score():
    p=at_eta(3600,4100,45)
    assert p["riskModel"]=="IFS" and p["visibilityModel"]=="GFS"
    assert p["riskScore"]>=25 and p["visibilityMeters"]==3600

@pytest.mark.parametrize("a,b,status,comparison",[(5000,5500,"LIVE","SAME_BAND"),
    (None,5500,"CACHED","SINGLE"),(None,None,"LIVE","MISSING"),(80,90,"STALE_CACHE","STALE")])
def test_coverage(a,b,status,comparison):
    assert at_eta(a,b,status=status)["modelCheck"]==comparison

def test_continuity():
    scores=[at_eta(v,v)['riskScore'] for v in [999,1000,1001]]
    assert max(scores)-min(scores)<0.2

def test_model_request_and_cache():
    now=datetime.now(timezone.utc).replace(minute=0,second=0,microsecond=0)
    times=[now.isoformat(),(now+timedelta(hours=1)).isoformat()]
    calls=[]
    def serve(req):
        calls.append(req.url.params["models"])
        return httpx.Response(200,json={"hourly":{"time":times,"visibility_gfs_global":[80,90],
                                                "visibility_ecmwf_ifs":[8400,8200]}})
    client=OpenMeteoClient(LocalWeatherCache(), lambda:httpx.Client(transport=httpx.MockTransport(serve)))
    for status in ("LIVE","CACHED"):
        s=client.fetch_hourly_series([(26,80)],now,now)[0]
        assert s["data_status"]==status and s["hourly"]["_models"]["IFS"]["visibility"][0]==8400
    assert calls==["gfs_global,ecmwf_ifs"]

def test_fallback():
    now=datetime.now(timezone.utc)
    def serve(req):
        if "models" in req.url.params:
            return httpx.Response(400)
        return httpx.Response(200,json={"hourly":{"time":[now.isoformat()],"visibility":[3200]}})
    c=OpenMeteoClient(LocalWeatherCache(), lambda:httpx.Client(transport=httpx.MockTransport(serve)))
    s=c.fetch_hourly_series([(26,80)],now,now)[0]
    p=_evaluate_points_at_offset([SampledPoint(0,26,80,0,now)],[s],0)[0]
    assert p["modelCheck"]=="SINGLE" and p["visibilityModel"]=="Best match"

def test_missing_visibility_does_not_hide_explicit_fog():
    p=at_eta(4700,None,45)
    assert p['modelCheck']=='SINGLE' and p['riskScore']>=25 and p['band']=='MODERATE'
    assert p['visibilityMeters']==4700 and p['visibilityModel']=='GFS'
