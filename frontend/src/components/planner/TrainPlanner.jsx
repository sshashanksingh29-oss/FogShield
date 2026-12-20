import {FiveDays,labelFor} from './FiveDays';
import { RiskBadge } from '../common/RiskBadge';
import { pointEvidence, routeNotice } from '../map/forecastLayers';
import { useState } from 'react';
import { ArrowRightLeft } from 'lucide-react';
import { apiClient } from '../../services/apiClient';
import { utcIsoToIstInput } from '../../utils/istTime';
import { RouteMap } from '../map/RouteMap';
import { VisibilityChart } from './VisibilityChart';
import { FogRiskBreakdown } from './FogRiskBreakdown';
import { WaypointForecast } from './WaypointForecast';

const panel = 'rounded-2xl border border-slate-200 bg-white p-5 dark:bg-navy-900 dark:border-navy-700';
const empty = [];
const day = offset => utcIsoToIstInput(new Date(Date.now()+offset*86400000).toISOString()).slice(0,10);
const metres = n => Number.isFinite(n) ? Math.round(n).toLocaleString('en-IN')+' m' : '—';

export function TrainPlanner({lang}) {
  const hi = lang==='hi';
  const [from,setFrom] = useState('CNB');
  const [date,setDate] = useState(()=>day(1));
  const [routes,setRoutes] = useState([]);
  const [selected,select] = useState(0);
  const [pending,busy] = useState(false);
  const [error,fail] = useState('');
  const route = routes[selected];
  const kanpur = hi?'कानपुर सेंट्रल':'Kanpur Central';
  const delhi = hi?'नई दिल्ली':'New Delhi';
  const cities = from==='CNB'?[kanpur,delhi]:[delhi,kanpur];
  function reset(){setRoutes([]);select(0);fail('');}
  async function submit(e){
    e.preventDefault();
    reset();busy(true);
    try {
      const data=await apiClient.analyzeRoute({mode:'train',from,date});
      setRoutes(data.routes);
    } catch(err){fail(err.message);}
    finally {busy(false);}
  }
  return <div className="space-y-5 text-navy-900 dark:text-slate-100">
    <form onSubmit={submit} className={panel}>
      <h1 className="font-display text-2xl font-bold">{hi?'ट्रेन यात्रा का पूर्वानुमान':'Train journey forecast'}</h1>
      <p className="mt-1 text-sm text-slate-500 dark:text-slate-300">{hi?'शताब्दी · अगले सात दिन · भारतीय समय':'Shatabdi services · Next seven days · IST'}</p>
      <FiveDays hi={hi} date={date} disabled={pending} onPick={d=>{reset();setDate(d.date)}}/>
      <div className="my-4 flex flex-wrap items-end gap-4">
        <div className="flex flex-1 flex-wrap items-center gap-3 py-1 font-semibold">
          {cities[0]}
          <button type="button" aria-label={hi?'दिशा बदलें':'Reverse direction'} disabled={pending} onClick={()=>{reset();setFrom(from==='CNB'?'NDLS':'CNB');}}
            className="rounded-lg border p-2 text-teal-600"><ArrowRightLeft size={18}/></button>
          {cities[1]}
        </div>
        <label className="grid gap-1 text-xs font-semibold">{hi?'यात्रा की तारीख':'Boarding date'}
          <input className="rounded-lg border bg-transparent p-3 text-sm dark:[color-scheme:dark]" required disabled={pending} type="date"
            min={day(0)} max={day(6)} value={date} onChange={e=>{reset();setDate(e.target.value);}}/>
        </label>
        <button disabled={pending} className="rounded-xl bg-teal-700 px-5 py-3 text-sm font-bold text-white disabled:opacity-60">
          {pending?(hi?'जाँच जारी है…':'Checking forecasts…'):(hi?'ट्रेन देखें':'Compare trains')}
        </button>
      </div>
      <p className="text-xs leading-5">{hi?'सहेजी गई समय सारणी और अनुमानित रेल मार्ग। यह ट्रेन की लाइव स्थिति या देरी का अनुमान नहीं है।':'Static timetable and approximate rail corridor. Weather forecasts cannot confirm train delays or cancellations.'} <a className="font-bold underline" href="https://enquiry.indianrail.gov.in/mntes/" target="_blank" rel="noreferrer">{hi?'NTES पर जाँचें':'Verify with NTES'}</a></p>
    </form>
    {error&&<p role="alert" className="rounded-xl bg-amber-50 p-4 text-amber-950">{error}</p>}
    {route&&<>
      <div className="grid gap-3 md:grid-cols-2">
        {routes.map((r,i)=><button key={r.routeId} type="button" aria-pressed={i===selected} onClick={()=>select(i)}
          className={panel+' text-left '+(i===selected?'ring-2 ring-teal-600':'')}>
          <div className="flex flex-wrap justify-between gap-2 font-semibold"><span>{r.name}</span>
            <span>{r.stations[0].departure} → {r.stations.at(-1).arrival} IST</span></div>
          <p className="mt-2 text-sm">{r.durationMinutes} min · {hi?'न्यूनतम दृश्यता':'Min visibility'} {metres(r.summary.minVisibilityMeters)}</p>
          {r.summary.minVisibilityMeters==null && r.summary.outlook ? <strong>{hi?'प्रारंभिक अनुमान':'Early outlook'} · {labelFor(r.summary.outlook,hi)}</strong>:<RiskBadge band={r.summary.band} size="sm"/>}
          <div className="mt-1 text-xs">{routeNotice(r.summary,hi)}</div>
          {r.summary.officialWarningActive&&<strong className="text-red-600">{hi?'मौसम चेतावनी':'Weather warning'}</strong>}
        </button>)}
      </div>
      <div className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950" role="status">
        {route.summary.officialWarningActive ? route.summary.officialWarnings?.[0]?.headline || 'Weather warning' :
          (hi?'स्थानीय कोहरा संभव है। चेतावनी की जानकारी अधूरी हो सकती है।':'Local fog is possible. Official warning coverage may be incomplete.')}
        {' '}<a className="font-semibold underline" href="https://mausam.imd.gov.in/responsive/districtWiseWarning.php" target="_blank" rel="noreferrer">{hi?'IMD जाँचें':'Check IMD'}</a>
      </div>
      <details className={panel}><summary className="cursor-pointer font-semibold">{hi?"स्टेशन विवरण":"Station details"}</summary>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-bold">{route.name} · {hi?'स्टेशन पूर्वानुमान':'Station forecasts'}</h2>
          <a className="text-xs underline" target="_blank" rel="noreferrer" href={'https://www.confirmtkt.com/train-schedule/'+route.routeId}>ConfirmTkt · {hi?'समय सारणी':'Timetable'}</a>
        </div>
        <div className="overflow-x-auto"><table className="mt-3 w-full whitespace-nowrap text-left text-sm">
          <thead><tr>{(hi?['स्टेशन','आगमन','प्रस्थान','दृश्यता','मॉडल अंक','संकेत']:['Station','Arrives','Departs','Visibility','Model score','Forecast signals']).map(x=><th className="p-2" key={x}>{x}</th>)}</tr></thead>
          <tbody>{route.stations.map(stop=>{
            const p=route.points[stop.index];
            return <tr key={stop.code} className="border-t border-slate-200 dark:border-navy-700">
              {[stop.name+' · '+stop.code,stop.arrival||'—',stop.departure||'—',metres(p.visibilityMeters),
                p.riskScore==null?'—':p.riskScore+'/100'+(p.dataQuality==='ESTIMATED'?' *':''),
                pointEvidence(p,hi)].map((x,i)=><td key={i} className="p-2.5">{x}</td>)}
            </tr>;
          })}</tbody>
        </table></div>
        <p className="mt-2 text-xs">{hi?'पहले स्टेशन पर प्रस्थान और बाकी पर आगमन के समय का अनुमान। * दृश्यता उपलब्ध नहीं।':'Forecast at boarding time, then scheduled arrival at each stop. * Estimated without visibility data.'}</p>
      </details>
      <RouteMap routes={[route]} selectedRouteId={route.routeId} hazards={empty}/>


    </>}
  </div>;
}
