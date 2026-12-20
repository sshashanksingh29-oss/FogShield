import {useState} from 'react';
import {Link} from 'react-router-dom';
import {Clock,CalendarDays,Route,Eye,MapPin,Flag,ArrowRight,Trash2,RefreshCw} from 'lucide-react';
import {tripHighlight} from '../map/TripSummary';
import {single} from '../map/forecastLayers';
import {labelFor} from './FiveDays';
import {apiClient} from '../../services/apiClient';
import {utcIsoToIstInput,istInputToUtcIso} from '../../utils/istTime';

export function snapshot(route,departureIso){
  const risk=tripHighlight(route,false,false), vis=tripHighlight(route,true,false);
  const s=route.summary||{};
  return {
    savedAt:new Date().toISOString(),departureIso,
    minutes:route.durationMinutes,km:route.distanceKm,alternative:route.isPrimary===false,
    demo:!!route.isMockRoute,band:risk?.band,peak:risk?.location,visibility:vis?.value,
    outlook:s.outlook,warning:!!s.officialWarningActive,early:!!s.early,
    partial:!!(risk?.partial||vis?.partial),
    limited:!!(s.early||risk?.partial||vis?.partial||route.isMockRoute) || (route.points||[]).some(p=>single(p)||p.modelCheck==='SPLIT')
  };
}
function Metric({icon:Icon,title,value}){
  return <div className="min-w-0">
    <dt className="flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-300"><Icon size={15}/>{title}</dt>
    <dd className="mt-1 font-semibold tabular-nums">{value||'—'}</dd>
  </div>;
}
const tones=['bg-teal-50 text-teal-800','bg-amber-100 text-amber-900','bg-orange-100 text-orange-900','bg-red-100 text-red-900'];
export function SavedTrip({item,hi,onRemove,onUpdate}){
  const tr=(a,b)=>hi?b:a;
  const s=item.trip;
  const past=!!s && Date.parse(s.departureIso)<Date.now();
  const [date,setDate]=useState(()=>utcIsoToIstInput(s&&!past?s.departureIso:new Date(Math.ceil((Date.now()+600000)/1800000)*1800000).toISOString()));
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const fmt=iso=>new Date(iso).toLocaleString(hi?'hi-IN':'en-IN',{timeZone:'Asia/Kolkata',day:'numeric',month:'short',year:'numeric',hour:'numeric',minute:'2-digit',hour12:true})+' IST';
  const mins=Number.isFinite(s?.minutes)?Math.round(s.minutes):null;
  const duration=mins===null?'':(mins>=60?Math.floor(mins/60)+tr(' h ',' घं '):'')+(mins%60||!mins?mins%60+tr(' min',' मि'):'');
  const band=(hi?['कम','मध्यम','ज़्यादा','गंभीर']:['Low','Moderate','High','Severe'])[s?.band];
  const open={preset:item};
  async function refresh(e){
    e.preventDefault();
    const iso=istInputToUtcIso(date);
    const delta=Date.parse(iso)-Date.now();
    if(!date || delta<0 || delta>7*86400000) return setError(tr('Choose a future time within seven days.','अगले सात दिनों में कोई समय चुनें।'));
    setBusy(true);setError('');
    try{
      const data=await apiClient.analyzeRoute({origin:item.origin,destination:item.destination,departureIso:iso,includeAlternatives:false});
      const route=data.routes?.[0];
      if(!route||route.isMockRoute) throw Error();
      const trip=snapshot(route,data.departureIso||iso);
      if(!trip.visibility&&trip.band==null&&(!trip.outlook||trip.outlook==='MISSING')) throw Error();
      onUpdate({...item,trip});
    }catch{setError(tr('No fresh forecast available. Try again later.','नया अनुमान उपलब्ध नहीं है। बाद में फिर कोशिश करें।'))}
    finally{setBusy(false)}
  }
  return <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-navy-700 dark:bg-navy-900">
    <header className="flex flex-wrap items-center justify-between gap-3">
      <Link to="/planner" state={open} className="flex flex-wrap items-center gap-2 text-lg font-bold hover:underline">
        <MapPin size={19} className="text-teal-600"/>{item.origin.label}<ArrowRight size={18}/>{item.destination.label}
      </Link>
      {s&&<span className={'rounded-full px-3 py-1 text-sm font-semibold '+(tones[s.band]||'bg-slate-100 text-slate-800')}>
        {band?tr('Saved fog risk · ','सहेजा जोखिम · ')+band:tr('Outlook · ','अनुमान · ')+labelFor(s.outlook,hi)}
      </span>}
    </header>
    {s?<div className="my-4">
      <p className="mb-4 text-xs text-slate-600 dark:text-slate-300">
        {s.demo&&tr('Demo route · ','डेमो मार्ग · ')}{s.alternative&&tr('Alternative route · ','वैकल्पिक मार्ग · ')}
        {tr('Forecast saved ','पूर्वानुमान सहेजा गया ')}{fmt(s.savedAt)}
        {past&&tr(' · Departure has passed',' · प्रस्थान समय बीत चुका है')}
        {s.early&&tr(' · Early estimate',' · शुरुआती अनुमान')}
        {s.limited&&tr(' · Limited confidence',' · सीमित भरोसा')}
        {s.partial&&tr(' · Partial coverage',' · अधूरी जानकारी')}
      </p>
      <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-3">
        <Metric icon={Route} title={tr('Distance','दूरी')} value={Number.isFinite(s.km)?Number(s.km.toFixed(1))+' km':''}/>
        <Metric icon={Clock} title={tr('Travel time','यात्रा का समय')} value={duration}/>
        <Metric icon={Eye} title={tr('Lowest visibility','न्यूनतम दृश्यता')} value={s.visibility}/>
        <Metric icon={CalendarDays} title={tr('Departure','प्रस्थान')} value={fmt(s.departureIso)}/>
        <Metric icon={Flag} title={tr('Estimated arrival','अनुमानित आगमन')} value={mins!==null?fmt(Date.parse(s.departureIso)+mins*60000):''}/>
        <Metric icon={MapPin} title={tr('Peak risk from start','शुरुआत से सर्वाधिक जोखिम')} value={s.peak}/>
      </dl>
      {s.warning&&<p className="mt-3 font-semibold text-amber-800 dark:text-amber-300">{tr('An official warning was active when saved.','सहेजते समय आधिकारिक चेतावनी जारी थी।')}</p>}
    </div>:<p className="my-4 text-sm">{tr('Choose a departure time to add distance, travel time and a fog forecast.','दूरी, यात्रा समय और कोहरे का अनुमान जोड़ने के लिए प्रस्थान समय चुनें।')}</p>}
    <div className="flex flex-wrap items-end gap-3 border-t border-slate-200 pt-4 dark:border-navy-700">
      {onUpdate&&!s?.alternative&&<form onSubmit={refresh} className="flex flex-wrap items-end gap-2">
        <label className="grid gap-1 text-xs">{tr('Check departure (IST)','प्रस्थान समय (IST)')}
          <input type="datetime-local" required disabled={busy} className="min-w-0 rounded-lg border bg-transparent p-2 text-sm dark:[color-scheme:dark]" value={date} onChange={e=>{setDate(e.target.value);setError('')}}/>
        </label>
        <button disabled={busy} className="flex items-center gap-2 rounded-lg bg-teal-700 px-3 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60"><RefreshCw className={busy?'animate-spin':''} size={15}/>{busy?tr('Checking…','जाँच जारी…'):s?tr('Update forecast','अनुमान अपडेट करें'):tr('Get trip details','यात्रा विवरण देखें')}</button>
      </form>}
      <Link to="/planner" state={open} className="py-2 text-sm font-semibold text-teal-700 underline dark:text-teal-300">{s?.alternative?tr('Compare routes again','मार्ग फिर देखें'):tr('Open planner','योजना खोलें')}</Link>
      {onRemove&&<button disabled={busy} className="ml-auto flex items-center gap-1 py-2 text-sm text-red-700 dark:text-red-300" onClick={onRemove}><Trash2 size={15}/>{tr('Delete','हटाएँ')}</button>}
    </div>
    {error&&<p role="alert" className="mt-2 text-sm text-red-700 dark:text-red-300">{error}</p>}
  </article>;
}
