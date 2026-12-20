"""Offline forecast checks. No provider credentials required."""
from datetime import datetime,timedelta,timezone
from unittest.mock import Mock
from src.engine import station_check as sc
from src.engine.weather_client import extract_snapshot_for_time,MetNoClient
from src.engine.fog_risk import compute_point_risk,_evaluate_points_at_offset
from src.engine.sampler import SampledPoint
from src.engine.weatherapi_backup import parse

dt=datetime(2026,12,20,23,30,tzinfo=timezone.utc)
eta=dt.timestamp()
pt=SampledPoint(0,28.56,77.1,0,dt)
times=[(dt+timedelta(hours=i)).isoformat() for i in (-2,-1,0)]

def test_cooling_is_evidence_based():
    def score(temps,humidity):
        h=dict(time=times,temperature_2m=temps,dew_point_2m=[10]*3,wind_speed_10m=[9]*3,
               relative_humidity_2m=[humidity]*3,visibility=[5000]*3)
        return compute_point_risk(extract_snapshot_for_time(h,dt,'LIVE',''))
    cold=score([14,13,12],90)
    assert 'COOLING' in cold['signals'] and cold['riskScore']>=25
    assert 'COOLING' not in score([12]*3,90)['signals']
    assert 'COOLING' not in score([14,13,12],105)['signals']

def test_missing_neighbour_is_unknown():
    h=dict(time=times,visibility=[1000,None,4500])
    assert extract_snapshot_for_time(h,dt-timedelta(minutes=10),'LIVE','').visibility_m is None

def test_location():
    h={'location':dict(lat=28.56,lon=77.1),'forecast':{'forecastday':[{'hour':[dict(time_epoch=eta,vis_km=4)]}]}}
    assert parse(h,'28.56,77.10')['visibility']==[4000]
    assert parse(h,'27.17,78') is None

def test_met_time_limit():
    cache=Mock()
    cache.get.return_value={'ttlEpoch':9999999999,'hourly':{'timeseries':[dict(time=dt.isoformat(),data={'instant':{'details':{'relative_humidity':110}}})]}}
    m=MetNoClient(cache=cache)
    assert m.fetch_point_forecast(28,77,dt+timedelta(minutes=31))['dataStatus']=='OUT_OF_RANGE'
    assert m.fetch_point_forecast(28,77,dt)['humidityPct'] is None

def test_temporary_fog_is_local():
    row=dict(icaoId='VIDP',lat=28.56,lon=77.1,issueTime=eta-7200,validTimeFrom=eta-3600,
             validTimeTo=eta+3600,fcsts=[dict(timeFrom=eta-60,timeTo=eta+60,visib=.25,wxString='FG',fcstChange='TEMPO')])
    stations=sc.stations([row],'taf',eta-3600)
    air=sc.match_taf(pt,eta,stations)
    assert air['metres']==402 and air['conditional'] and air['caution']
    assert not sc.match_taf(pt,eta+60,stations)
    assert not sc.match_taf(SampledPoint(0,27,78,0,dt),eta,stations)
    assert not sc.stations([row],'taf',eta-8000)
    assert not sc.stations([dict(row,issueTime=eta-60000)],'taf',eta)
    data=dict(hourly={'time':times,'visibility':[5000]*3},data_status='LIVE',fetched_at_iso=times[0])
    result=_evaluate_points_at_offset([pt],[data],offset_hours=0,airports=stations)[0]
    assert result['visibilityMeters']==5000 and 'AIRPORT_CAUTION' in result['signals']

def test_no_lookahead(monkeypatch):
    monkeypatch.setattr(sc,'_pending',{})
    monkeypatch.setattr(sc,'_matched',{})
    p=dict(dataStatus='LIVE',visibilityMeters=3000,etaIso=dt.isoformat(),lat=28.56,lng=77.1)
    def obs(t,v):
        return sc.stations([dict(icaoId='VIDP',lat=28.56,lon=77.1,obsTime=t,visib=v)],'metar',t)
    assert sc.audit([p],obs(eta-4000,2),eta-4000)['count']==0
    assert sc.audit([],obs(eta-1000,.3),eta-1000)['count']==0
    assert sc.audit([],obs(eta,'6+'),eta)['count']==0
    for _ in range(2):
        assert sc.audit([],obs(eta,.25),eta)==dict(count=1,misses=1,maeM=2598,lowCount=1)
