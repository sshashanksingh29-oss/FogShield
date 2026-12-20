"""Offline tests. All inputs are synthetic, not observations."""
from datetime import datetime,timedelta,timezone
import pytest
from src.engine.fog_risk import _evaluate_points_at_offset,_apply_met
from src.engine.weather_client import MetNoClient
from src.engine.sampler import SampledPoint

WHEN=datetime(2026,12,20,23,30,tzinfo=timezone.utc)
WET=dict(dataStatus="LIVE",temperatureC=10,dewPointC=9,humidityPct=94,windSpeedKmh=5)

def run(met,v=3280,status='LIVE'):
    row=dict(hourly=dict(time=[WHEN.isoformat()],visibility=[v],temperature_2m=[19],
        dew_point_2m=[9],relative_humidity_2m=[51],wind_speed_10m=[17]),data_status=status,fetched_at_iso=WHEN.isoformat())
    pts=_evaluate_points_at_offset([SampledPoint(0,28,77,0,WHEN)],[row],offset_hours=0)
    _apply_met(pts,{0:met})
    return pts[0]

@pytest.mark.parametrize('visibility,expected',[(3280,'LOW'),(850,'MODERATE'),(350,'HIGH'),(100,'SEVERE'),(None,'UNKNOWN')])
def test_direct(visibility,expected):
    assert run(None,visibility)['band']==expected

def test_floor():
    p=run(WET)
    assert p['band']=='MODERATE' and p['riskScore']==25 and p['baseRiskScore']<25
    assert p['visibilityMeters']==3280 and p['riskAdjustment']=='MET_MOISTURE'
    assert run(dict(dataStatus="LIVE",fogSymbol=True))['riskScore']==25
    assert run(WET,100)['band']=='SEVERE'
    assert run(WET,None)['band']=='UNKNOWN'
    assert run(WET,status='STALE_CACHE')['band']=='UNKNOWN'

@pytest.mark.parametrize('field,value',[('temperatureC',8),('windSpeedKmh',10),('humidityPct',101),
    ('humidityPct',70),('dewPointC',None),('dataStatus','OUT_OF_RANGE')])
def test_no_false_floor(field,value):
    assert run({**WET,field:value})['band']=='LOW'

def test_period_match():
    start=WHEN.replace(minute=0)
    def hour(i,symbol):
        return dict(time=(start+timedelta(hours=i)).isoformat(),data=dict(instant=dict(details={}),
            next_1_hours=dict(summary=dict(symbol_code=symbol))))
    series=[hour(0,'fog'),hour(1,'clearsky_night'),hour(2,'fog')]
    def check(minute):
        return MetNoClient._select(series,'LIVE','',start+timedelta(minutes=minute))['fogSymbol']
    assert check(59) and not check(60) and not check(119) and check(120)
