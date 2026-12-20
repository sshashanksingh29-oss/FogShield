import os,time,unittest,httpx
from datetime import datetime,timedelta,timezone
from unittest.mock import Mock,patch
from src.engine import weatherapi_backup as backup
from src.engine.fog_risk import MetNoClient,SampledPoint,IST_TZ,analyze_routes

class Weather:
    def __init__(self):
        self.station_jobs=[True]
    def fetch_hourly_series(self,coordinates,start_dt,end_dt):
        return [dict(hourly={},data_status="UNAVAILABLE",fetched_at_iso=start_dt.isoformat()) for p in coordinates]

class Tests(unittest.TestCase):
    def setUp(self):
        self.dt=(datetime.now(IST_TZ)+timedelta(days=5)).replace(hour=5,minute=0,second=0,microsecond=0)
        backup._cache.clear()
        backup._short_only_until=0
    @patch('src.engine.station_check.ready',return_value=(None,None))
    def test_early(self,ready):
        met=MetNoClient(cache=Mock())
        base=self.dt.astimezone(timezone.utc)-timedelta(days=5)
        rows=[dict(time=(base+timedelta(hours=i)).isoformat(),data={'instant':{'details':dict(relative_humidity=96,air_temperature=10,dew_point_temperature=9,wind_speed=1)}}) for i in range(0,7*24,6)]
        met.cache.get.return_value={'ttlEpoch':9999999999,'hourly':{'timeseries':rows}}
        route=dict(routeId="test",name='x',coordinates=[(28.6,77.2),(27.2,78)],distanceKm=203,durationMinutes=150)
        result=analyze_routes([route],self.dt,Weather(),met_no_client=met,departure_offsets=(0,))['routes'][0]
        s=result['summary']
        self.assertEqual(len(s['days']),5)
        self.assertEqual(s['days'][-1]['date'],str(self.dt.date()))
        self.assertEqual(s['outlook'],'POSSIBLE')
        self.assertTrue(all(p['visibilityMeters'] is None and p['riskScore'] is None for p in result['points']))
        self.assertIsNone(met.outlook(28.6,77.2,base+timedelta(days=9)))
    def get_data(self,n):
        return httpx.Response(200,json={'forecast':{'forecastday':[dict(hour=[dict(time_epoch=int((self.dt+timedelta(days=i-5)).timestamp()),vis_km=3)]) for i in range(n)]}})
    @patch.dict(os.environ,WEATHERAPI_KEY='test')
    def check_days(self,n):
        with patch.object(backup._client,'get',return_value=self.get_data(n)) as get:
            series=[None]
            backup.fill(series,[SampledPoint(0,28,77,0,self.dt)],time.monotonic()+5)
            self.assertEqual(get.call_args.kwargs['params']['days'],7)
            self.assertEqual(backup.covers(series[0],self.dt),n==7)
            if n==3:
                dt=self.dt-timedelta(days=4)
                backup.fill(series,[SampledPoint(0,28,77,0,dt)],time.monotonic()+5)
                self.assertTrue(backup.covers(series[0],dt))
    def test_extended(self): self.check_days(7)
    def test_short(self): self.check_days(3)

if __name__=='__main__': unittest.main()
