from datetime import datetime,timedelta,timezone
import httpx
from src.engine.weather_client import extract_snapshot_for_time
from src.engine.fog_risk import compute_point_risk
from src.providers.warning_provider import SachetCapWarningProvider

def snap(values):
    return extract_snapshot_for_time({"time":["2026-12-18T22:00","2026-12-18T23:00"],
        "visibility":values},datetime.fromisoformat("2026-12-19T04:00+05:30"),"LIVE","x")

def test_midnight_ist_and_dip():
    s=snap([150,5050])
    assert s.visibility_m==2600 and len(s.visibility_hours)==2
    assert 'NEARBY_LOW' in compute_point_risk(s)['signals']
    assert compute_point_risk(s)['riskScore']>=25

def test_incomplete():
    for v in (None,-1,float('nan')):
        assert snap([v,5050]).visibility_m is None

def test_feed_over_eight():
    expires=(datetime.now(timezone.utc)+timedelta(hours=4)).isoformat()
    feed=''.join(f'<a href="FetchXMLFile?identifier={i}">Fog</a>' for i in range(43))
    def handler(req):
        if 'rss' in req.url.path:
            return httpx.Response(200,text=feed)
        return httpx.Response(200,text=f"""<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">
        <identifier>{req.url.params['identifier']}</identifier><status>Actual</status>
        <msgType>Alert</msgType><info><event>Dense fog</event><expires>{expires}</expires>
        <area><polygon>26,80 28,80 28,82 26,82 26,80</polygon></area></info></alert>""")
    prov=SachetCapWarningProvider(lambda:httpx.Client(transport=httpx.MockTransport(handler)))
    alerts,status,_=prov.fetch_active_fog_warnings()
    assert len(alerts)==43 and status=='LIVE' and prov.check_stats['read']==43
