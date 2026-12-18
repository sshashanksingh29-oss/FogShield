from datetime import datetime, timedelta, timezone
from unittest.mock import Mock
import httpx
import pytest

from src.engine.fog_risk import analyze_routes,compute_point_risk
from src.engine.weather_client import WeatherSnapshot
from src.providers.warning_provider import (SachetCapWarningProvider, _feed_entries,
     _fog_text, match_warnings_for_route, parse_cap_xml)


@pytest.mark.parametrize("code,vis,expected",[(0,4500,"LOW"),(45,4500,"MODERATE"),
    (48,4500,"MODERATE"),(0,900,"MODERATE"),(0,400,"HIGH"),(0,150,"SEVERE")])
def test_fog_or_reduced_visibility_not_diluted(code,vis,expected):
    risk=compute_point_risk(WeatherSnapshot(visibility_m=vis,temperature_c=15,dew_point_c=2,
        humidity_pct=40,wind_speed_kmh=17,precipitation_mm=0,weather_code=code,
        forecast_hour_iso="",data_status="LIVE",fetched_at_iso=""))
    assert risk["band"]==expected
    assert ("FOG_CODE" in risk["signals"])==(code in (45,48))


def test_hindi_and_feed_variants():
    link="https://sachet.ndma.gov.in/cap_public_website/FetchXMLFile?identifier=123"
    assert _feed_entries(f'<a href="{link}"><b>घना कोहरा</b></a>')[0][0]=="123"
    assert _fog_text("घने कोहरे की संभावना")
    assert not _fog_text("mistake")
    rss=f"<rss><channel><item><title>कोहरा</title><link>{link}</link></item></channel></rss>"
    expires=(datetime.now(timezone.utc)+timedelta(hours=2)).isoformat()
    cap=f"""<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2"><status>Actual</status>
    <msgType>Alert</msgType><info><event>घना कोहरा</event><expires>{expires}</expires>
    <area><areaDesc>लखनऊ</areaDesc><polygon>26,80 28,80 28,82 26,82 26,80</polygon></area></info></alert>"""
    def handler(req):
        return httpx.Response(200,text=rss if "rss" in req.url.path else cap)
    provider=SachetCapWarningProvider(lambda:httpx.Client(transport=httpx.MockTransport(handler)))
    alerts,status,_=provider.fetch_active_fog_warnings()
    assert status=="LIVE" and alerts[0]["event"]=="घना कोहरा"
    assert parse_cap_xml(cap.replace("Actual","Test")) is None


def test_polygon_only_highlights_checkpoints_at_valid_times():
    dep=datetime.now(timezone.utc)+timedelta(hours=1)
    warn=Mock()
    w=dict(effectiveIso=dep.isoformat(),expiresIso=(dep+timedelta(minutes=20)).isoformat(),
           polygons=[[(25,74),(27,74),(27,76),(25,76)]])
    warn.fetch_active_fog_warnings.return_value=([w],"PARTIAL",None)
    client=Mock()
    client.fetch_hourly_series.return_value=[dict(hourly={"time":[dep.isoformat(),(dep+timedelta(hours=1)).isoformat()],
        "visibility":[5400]*2,"relative_humidity_2m":[50]*2,"wind_speed_10m":[16]*2,
        "temperature_2m":[12]*2,"dew_point_2m":[3]*2,"weather_code":[0]*2},
        data_status="LIVE",fetched_at_iso="")]*5
    route=dict(routeId="r",name="test",coordinates=[(26,75),(26.2,75)],distanceKm=32,durationMinutes=60)
    result=analyze_routes([route],dep,client,departure_offsets=(0,),warning_provider=warn)
    assert [p["warningAtEta"] for p in result["routes"][0]["points"]]==[True,True,False,False,False]
    assert result["recommendedDeparture"] is None
    w["polygons"]=[]
    w["areaDesc"]="उन्नाव"
    result=analyze_routes([route],dep,client,departure_offsets=(0,),warning_provider=warn,
        origin_label="Lucknow",destination_label="Kanpur")
    assert result["routes"][0]["summary"]["officialWarningActive"]
    assert not any(p["warningAtEta"] for p in result["routes"][0]["points"])
    w["expiresIso"]=dep.isoformat()
    assert not match_warnings_for_route([w],"Lucknow","Kanpur",[(26,75)],dep,dep+timedelta(hours=1))
