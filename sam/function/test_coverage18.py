"""Offline coverage tests using synthetic forecasts."""
import os,time,unittest
from datetime import datetime,timedelta,timezone
from unittest.mock import Mock,patch
from test_outlook13 import Weather
from src.engine.fog_risk import MetNoClient, SampledPoint, analyze_routes, route_checks, _evaluate_points_at_offset
from src.engine.weather_client import _grid_key
from src.engine import weatherapi_backup as backup

class Coverage(unittest.TestCase):
    def setUp(self):
        self.dt=(datetime.now(timezone.utc)+timedelta(days=1)).replace(minute=0,second=0,microsecond=0)
        self.points=[SampledPoint(i,28+i*.01,77,8*i,self.dt+timedelta(minutes=6*i)) for i in range(27)]
        self.hours=[(self.dt+timedelta(hours=i)).isoformat() for i in range(6)]
        self.item=dict(hourly=dict(time=self.hours,visibility=[4000]*6),
                       data_status='LIVE',fetched_at_iso=self.dt.isoformat())

    @patch('src.engine.station_check.ready',return_value=(None,None))
    def test_local_signal(self,ready):
        client=Weather()
        client.fetch_hourly_series=Mock(return_value=[self.item]*27)
        met=MetNoClient(cache=Mock())
        def cached(grid,bucket):
            fog=grid==_grid_key(self.points[7].lat,77)
            details=dict(relative_humidity=55,air_temperature=20,dew_point_temperature=10,wind_speed=4)
            rows=[dict(time=h,data=dict(instant=dict(details=details),
                  next_1_hours=dict(summary=dict(symbol_code='fog' if fog and i==0 else 'clearsky'))))
                  for i,h in enumerate(self.hours)]
            return dict(ttlEpoch=9999999999,hourly=dict(timeseries=rows))
        met.cache.get.side_effect=cached
        route=dict(railSamples=self.points,routeId='t',name='test',coordinates=[(28,77),(28.26,77)],distanceKm=208,durationMinutes=156)
        result=analyze_routes([route],self.dt,client,met_no_client=met,departure_offsets=(0,))['routes'][0]
        self.assertEqual(result['summary']['weatherChecks'],27)
        self.assertEqual(result['summary']['visibilityChecks'],27)
        self.assertEqual([p['index'] for p in result['points'] if p['band']=='MODERATE'],[7])
        self.assertEqual(result['points'][6]['band'],'LOW')
        self.assertTrue(all(p['visibilityMeters']==4000 for p in result['points']))
        self.assertFalse(met.window_check(28.07,77,self.dt+timedelta(hours=1))['fogSymbol'])

    @patch.dict(os.environ,WEATHERAPI_KEY='test')
    def test_single_visibility_cross_check(self):
        extra=dict(hourly={'_models':{backup.SOURCE:dict(time=self.hours,visibility=[300]*6)}},
                   data_status='LIVE',fetched_at_iso=self.dt.isoformat())
        series=[self.item]
        with patch.object(backup,'lookup',return_value=extra),patch.object(backup,'_cache',{}):
            backup.fill(series,self.points[:1],time.monotonic()+5)
        p=_evaluate_points_at_offset(self.points[:1],series,0)[0]
        self.assertEqual((p['band'],p['modelCheck'],p['visibilityMeters']),('HIGH','SPLIT',300))
        self.assertFalse(backup.needs_check(series[0],self.dt))

    def test_two_dates_one_request(self):
        import httpx
        from contextlib import nullcontext
        cache=Mock()
        store={}
        cache.get.side_effect=lambda k,b:store.get((k,b))
        cache.put.side_effect=lambda k,b,item,ttl_epoch:store.update({(k,b):item})
        client=Mock()
        met=MetNoClient(cache=cache,http_client_factory=lambda:nullcontext(client))
        met.route_deadline=time.monotonic()+3
        rows=[dict(time=(self.dt+timedelta(days=i)).isoformat(),data=dict(
              instant=dict(details=dict(relative_humidity=70+i)),
              next_1_hours=dict(summary=dict(symbol_code=code))))
              for i,code in enumerate(['fog','clearsky'])]
        client.get.return_value=httpx.Response(200,request=httpx.Request('GET','https://example.org'),
             json=dict(properties=dict(timeseries=rows)))
        first=met.fetch_point_forecast(28,77,self.dt)
        other=met.fetch_point_forecast(28,77,self.dt+timedelta(days=1))
        gap=met.fetch_point_forecast(28,77,self.dt+timedelta(hours=5))
        self.assertTrue(first['fogSymbol'])
        self.assertFalse(other['fogSymbol'])
        self.assertEqual(other['humidityPct'],71)
        self.assertEqual(gap['dataStatus'],'OUT_OF_RANGE')
        client.get.assert_called_once()

    def test_sampling(self):
        self.assertEqual(sorted(route_checks(list(range(27)))),list(range(27)))
        order=route_checks(list(range(120)))
        self.assertEqual(len(set(order)),32)
        self.assertEqual(order[:3],[0,119,60])

if __name__=='__main__': unittest.main()
