import {labelFor} from '../planner/FiveDays';
import { Clock, Eye, MapPin, CloudFog, Info, AlertTriangle, ChevronDown } from 'lucide-react';
import { formatIstTime } from '../../utils/istTime';
import { single, warningDetails, riskSummary, modelValue } from './forecastLayers';

const colours = [
  'text-teal-700 dark:text-teal-300','text-amber-700 dark:text-amber-300',
  'text-orange-700 dark:text-orange-300','text-red-700 dark:text-red-300'
];
const usable = p => p && !['STALE_CACHE','OUT_OF_RANGE','UNAVAILABLE'].includes(p.dataStatus)
  && Number.isFinite(p.visibilityMeters) && p.visibilityMeters>=0;

export function tripHighlight(route, visibility, hi) {
  const points=route.points || [];
  const valid=points.filter(p=>usable(p) && (visibility || Number.isFinite(p.riskScore)));
  if(!valid.length) return null;
  const best=valid.reduce((prev,p)=>(visibility ? p.visibilityMeters<prev.visibilityMeters : p.riskScore>prev.riskScore) ? p : prev);
  const band=Math.min(3,Math.max(0,Math.floor(best.riskScore/25)));
  const names=hi?['कम','मध्यम','ज़्यादा','गंभीर']:['Low','Moderate','High','Severe'];
  const distance=hi?'किमी':'km';
  const m=best.visibilityMeters;
  const value=visibility ? (m>=1000 ? Number((m/1000).toFixed(2))+' '+distance : Math.round(m)+(hi?' मी':' m')) : names[band];
  const segments=route.segments || [];
  const atPeak=s=>s && usable(points[s.fromIndex]) && usable(points[s.toIndex]) &&
    Number.isFinite(s.riskScore) && s.riskScore===best.riskScore;
  const i=visibility ? -1 : segments.findIndex(atPeak);
  let start=best, end=best;
  if(i>=0){
    start=points[segments[i].fromIndex];
    let j=i;
    while(atPeak(segments[j+1]) && segments[j].toIndex===segments[j+1].fromIndex) j++;
    end=points[segments[j].toIndex];
  }
  const location=(best.riskAdjustment || start===end ? best.distanceKm : start.distanceKm+'–'+end.distanceKm)+' '+distance;
  const time=best.etaIso && Number.isFinite(Date.parse(best.etaIso)) ? formatIstTime(best.etaIso).toUpperCase()+' IST' : '—';
  return {value,location,time,band,partial:valid.length<points.length};
}

function Metric({icon:Icon,label,value,tone=''}) {
  return <div className="min-w-0">
    <dt className="flex items-center gap-1.5 text-xs font-medium text-slate-600 dark:text-slate-300">
      <Icon size={15} aria-hidden="true" className="shrink-0"/>{label}
    </dt>
    <dd className={'mt-1 text-base font-bold tabular-nums sm:text-lg '+tone}>{value}</dd>
  </div>;
}

export function TripSummary({route,hi,layer}) {
  if(!route) return null;
  const s=route.summary||{}, pts=route.points||[], tr=(en,hindi)=>hi?hindi:en;
  const risk=tripHighlight(route,false,hi), vis=tripHighlight(route,true,hi);
  const h=layer==='visibility'?vis:risk;
  const valid=pts.filter(usable);
  const split=pts.some(p=>p.modelCheck==="SPLIT");
  const limited=split||s.early||valid.some(single)||valid.length<pts.length||route.isMockRoute;
  const early=s.outlook && s.outlook!=='MISSING';
  const caution=["MOISTURE_CAUTION","CONFLICTING_SOURCES"].includes(s.forecastAgreement)||pts.some(p=>p.airport?.caution||p.signals?.some(k=>['MET_FOG','MET_MOISTURE','FOG_CODE','MIST'].includes(k)));
  return <section className="mt-3 text-slate-900 dark:text-slate-100" aria-live="polite">
    {route.isMockRoute&&<p className="mb-2 font-bold text-amber-800 dark:text-amber-300">{tr('Demo route only. Distances and times are approximate.','डेमो मार्ग। समय और दूरी अनुमानित हैं।')}</p>}
    {s.officialWarningActive&&<div role="alert" className="mb-3 rounded-lg bg-red-50 p-3 text-red-900">
      <strong>{tr('Official warning active','आधिकारिक चेतावनी जारी है')}</strong>
      {s.officialWarnings?.map((w,i)=><p key={i}>{w.headline}</p>)}
    </div>}
    {h?<dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      <Metric icon={CloudFog} label={tr('Fog risk','कोहरे का जोखिम')} value={risk?.value||'—'} tone={risk?colours[risk.band]:''}/>
      <Metric icon={Eye} label={tr('Lowest visibility','न्यूनतम दृश्यता')} value={vis?.value||'—'}/>
      <Metric icon={MapPin} label={layer==='visibility'?tr('Lowest visibility at','न्यूनतम दृश्यता का स्थान'):tr('Peak risk from start','शुरुआत से सबसे अधिक जोखिम')} value={h.location}/>
      <Metric icon={Clock} label={tr('Arrival there','वहाँ पहुँचने का समय')} value={h.time}/>
    </dl>:early?<div className="py-2">
      <p className="text-sm">{tr('Early fog outlook','कोहरे का प्रारंभिक अनुमान')}</p>
      <strong className="text-xl">{labelFor(s.outlook,hi)}</strong>
      <p className="text-sm">{tr('Detailed visibility is unavailable. Check again closer to departure.','दृश्यता उपलब्ध नहीं है। यात्रा से पहले फिर जाँचें।')}</p>
    </div>:<strong>{tr('No current forecast for this route','मार्ग का पूर्वानुमान उपलब्ध नहीं है')}</strong>}
    <div className="mt-3 text-sm text-slate-700 dark:text-slate-200">
      {Number.isInteger(s.weatherChecks)&&<p className="mb-1 text-xs">
        {tr('Visibility','दृश्यता')} {s.visibilityChecks}/{pts.length} · {tr('Extra fog checks','अतिरिक्त कोहरा जाँच')} {s.weatherChecks}/{pts.length}
        {valid.some(single)&&tr(' · One visibility source at '+valid.filter(single).length+' points',' · '+valid.filter(single).length+' स्थानों पर दृश्यता का एक स्रोत')}
      </p>}
      {h&&limited&&<span>{tr('Limited confidence. ','सीमित भरोसा। ')}</span>}
      {h&&h.partial&&<span>{tr('Some sections have no fresh forecast. ','कुछ हिस्सों का ताज़ा अनुमान नहीं है। ')}</span>}
      {h&&split&&<span>{tr("Forecasts differ. ","पूर्वानुमानों में अंतर है। ")}</span>}
      {h&&caution&&risk?.band===0&&<span>{tr('Fog is possible in places. ','कुछ जगह कोहरा संभव है। ')}</span>}
      {s.early&&h&&<span>{tr('Early estimate. ','प्रारंभिक अनुमान। ')}</span>}
      {tr('Recheck before leaving. ','यात्रा से पहले फिर जाँचें। ')}
      <a href="https://mausam.imd.gov.in/responsive/districtWiseWarning.php" target="_blank" rel="noreferrer" className="font-semibold underline">{tr('Check IMD warnings','IMD चेतावनी देखें')}</a>
    </div>
  </section>
}
