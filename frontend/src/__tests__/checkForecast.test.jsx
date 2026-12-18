import {it,expect} from 'vitest';
import {forecastCsv,evaluate} from '../components/planner/CheckForecast';
const p={lat:26,lng:80,dataStatus:'LIVE',etaIso:'2026-12-20T04:00:00+05:30',fetchedAtIso:'2026-12-18T06:00:00Z',modelForecasts:{GFS:{visibility:90},IFS:{visibility:2100}}};
it('uses paired forecasts and measured zero, excluding stale and missing rows',()=>{
 const csv=forecastCsv([p,{...p,dataStatus:'STALE_CACHE'},{...p,lat:27},{...p,lat:28}]);
 expect(csv.split('\n')).toHaveLength(4);
 const scores=evaluate(csv.replace(',2100,',',2100,0')+'2500');
 expect(scores[2]).toMatchObject({n:2,miss:0,falseAlarm:1,error:2500});
 expect(scores[1]).toMatchObject({n:2,miss:1,falseAlarm:0});
});
it('rejects negative observations',()=>expect(()=>evaluate(forecastCsv([p])+'-1')).toThrow());
