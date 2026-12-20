"""Offline checks for the deployed planner. Run with pytest from sam/function."""
from datetime import datetime,timezone
from dataclasses import replace
from src.engine.fog_risk import compute_point_risk, _evaluate_points_at_offset
from src.engine.weather_client import WeatherSnapshot
from src.engine.sampler import SampledPoint
from src.engine import weatherapi_backup as backup
from unittest.mock import patch

DRY=WeatherSnapshot(10000,20,8,50,17,0,0,"","LIVE","")

def point(v, **kw):
    return compute_point_risk(replace(DRY,visibility_m=v,**kw))

def test_range():
    scores=[point(v)["riskScore"] for v in (10000,8450,3280,2000,1000,500,200,50)]
    assert all(a<b for a,b in zip(scores,scores[1:]))
    assert point(3280)["band"]=="LOW"
    assert point(3780,mist=True)["band"]=="MODERATE"
    assert point(8000,humidity_pct=96,dew_point_c=19.6,wind_speed_kmh=4)["riskScore"]>=25

def test_missing_and_stale():
    assert point(None)["riskScore"] is None
    assert point(8500,data_status="STALE_CACHE")["band"]=="UNKNOWN"

def test_backup_preserves_fog_code():
    now=datetime.now(timezone.utc)
    def series(v,code):
        return dict(data_status="LIVE",fetched_at_iso=now.isoformat(),
                    hourly={"time":[now.isoformat()],"visibility":[v],"weather_code":[code]})
    primary=series(None,45)
    item=series(8000,None)
    item["hourly"]={"_models":{backup.SOURCE:item["hourly"]}}
    samples=[SampledPoint(0,27,78,0,now)]
    result=[primary]
    with patch.dict(backup.os.environ,WEATHERAPI_KEY="test"),patch.object(backup,"lookup",return_value=item),patch.object(backup,"_cache",{}):
        backup.fill(result,samples,backup.time.monotonic()+1)
    p=_evaluate_points_at_offset(samples,result,0)[0]
    assert p["visibilityMeters"]==8000 and p["riskScore"]>=25
    assert "FOG_CODE" in p["signals"]
    assert len(item["hourly"]["_models"])==1
