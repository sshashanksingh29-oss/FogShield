"""Offline concurrency and waypoint ordering checks. Run with backend dependencies."""
import sys, os
from threading import Barrier
from datetime import datetime, timezone, timedelta
os.environ["FOGSHIELD_ENV"]="local"
sys.path.insert(0,os.path.join(os.path.dirname(__file__),"function"))
import app
from src.engine.weather_client import OpenMeteoClient
from src.providers.dynamo_repo import LocalWeatherCache
from src.providers.geo_provider import get_geo_provider, RoadGeoProvider
os.environ["FOGSHIELD_OSRM_URL"]="https://router.project-osrm.org"
assert isinstance(get_geo_provider(),RoadGeoProvider)
sync=Barrier(3,timeout=4)
class Weather(app.SampleWeather):
    def fetch_hourly_series(self,**kw):
        sync.wait()
        return super().fetch_hourly_series(**kw)
class Warnings:
    def fetch_active_fog_warnings(self):
        sync.wait()
        return [],"UNAVAILABLE",None
class Met:
    def fetch_point_forecast(self,*args):
        sync.wait()
        return None
now=datetime.now(timezone.utc)
routes=app.get_mock_routes({"label":"Lucknow"},{"label":"Kanpur"},False)
result=app.analyze_routes(routes,now,Weather(),departure_offsets=(0,),warning_provider=Warnings(),met_no_client=Met())
assert result['routes'][0]['summary']['band']=='SEVERE'
pair=Barrier(2,timeout=4)
client=OpenMeteoClient(cache=LocalWeatherCache())
def batch(**kw):
    indexes=kw["missing_indices"]
    if indexes[0]<40: pair.wait()
    for i in indexes: kw["results"][i]=i
client._fetch_missing_batch=batch
assert client.fetch_hourly_series([(26+i/10,80) for i in range(62)],now,now+timedelta(hours=9))==list(range(62))
print('PASS parallel forecasts, warnings, 62 ordered points, routing configuration')
