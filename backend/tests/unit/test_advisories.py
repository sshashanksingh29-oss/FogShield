from datetime import datetime, timezone
import httpx
from src.providers.warning_provider import match_warnings_for_route, SachetCapWarningProvider
from src.engine.weather_client import extract_snapshot_for_time
from src.engine.fog_risk import _summarize_evaluated_points, _evaluate_points_at_offset
from src.engine.sampler import sample_route_coordinates
from src.common.mock_routes import get_mock_routes

DEP = datetime(2026,12,18,0,30,tzinfo=timezone.utc)

def samples():
    route = get_mock_routes({'label':'Lucknow'},{'label':'Kanpur'},False)[0]
    points = sample_route_coordinates(route['coordinates'],115,DEP,declared_distance_km=route['distanceKm'])
    assert points[-1].distance_km == 91
    assert points[-1].eta_iso == '2026-12-18T02:25:00Z'
    hourly={'time':[f'2026-12-18T0{i}:00' for i in range(4)],'visibility':[4740]*4,
            'temperature_2m':[12]*4,'dew_point_2m':[3]*4,'relative_humidity_2m':[30]*4}
    return _evaluate_points_at_offset(points,[dict(hourly=hourly,data_status='LIVE',fetched_at_iso='x')]*len(points),0)

def test_partial_warning_feed_cannot_give_clear():
    for status in ['UNAVAILABLE','PARTIAL','STALE_CACHE']:
        s=_summarize_evaluated_points(samples(),warning_status=status)
        assert s['band']=='LOW' and not s['canShowAllClear']
        assert s['forecastAgreement']=='PARTIAL_DATA'

def test_matches_only_valid_region_and_time():
    def matches(area,expiry):
        return match_warnings_for_route([dict(areaDesc=area,expiresIso=expiry)],'Lucknow, Uttar Pradesh','Kanpur, Uttar Pradesh',[],DEP,DEP)
    assert not matches('Madhya Pradesh','2026-12-19T00:00:00Z')
    assert not matches('East Uttar Pradesh',DEP.isoformat())
    w=matches('East Uttar Pradesh','2026-12-19T00:00:00Z')
    assert w
    s=_summarize_evaluated_points(samples(),official_warnings=w,warning_status='LIVE')
    assert s['officialWarningActive'] and not s['canShowAllClear']
    assert s['forecastAgreement']=='CONFLICTING_OFFICIAL_WARNING'

def test_no_extrapolation_outside_valid_hours():
    snap=extract_snapshot_for_time({'time':['2026-12-18T01:00'],'visibility':[5000]},DEP,'LIVE','x')
    assert snap.visibility_m is None and snap.data_status=='OUT_OF_RANGE'

def test_partial_visibility_and_min_location():
    points=samples()
    points[0]['visibilityMeters']=None
    points[-1]['visibilityMeters']=4250
    s=_summarize_evaluated_points(points)
    assert s['dataStatus']=='PARTIAL'
    assert 'km 91' in s['factors'][0]

def test_incomplete_feed_not_reported_as_live():
    for raw,expected in [('<html>Oops</html>','UNAVAILABLE'),(''.join(f'<a href="FetchXMLFile?identifier={i}">Dense fog</a>' for i in range(9)),'PARTIAL')]:
        provider=SachetCapWarningProvider(lambda:httpx.Client(transport=httpx.MockTransport(lambda req:httpx.Response(200,text=raw))))
        assert provider.fetch_active_fog_warnings()[1]==expected
