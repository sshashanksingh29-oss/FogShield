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
  const visibility=layer==='visibility';
  const h=tripHighlight(route,visibility,hi);
  const s=route.summary || {}, c=s.modelCounts, pts=route.points || [];
  const tr=(en,hindi)=>hi?hindi:en;
  const split=pts.find(p=>p.modelCheck==='SPLIT');
  const warning=s.officialWarningActive;
  const backup=pts.filter(p=>usable(p) && p.visibilityModel==='WeatherAPI.com').length;
  const measured=pts.filter(usable);
  const lowest=measured.length?Math.min(...measured.map(p=>p.visibilityMeters)):null;
  const peak=h?Math.max(...measured.map(p=>p.riskScore??0)):null;
  const mist=measured.some(p=>p.signals?.includes('MIST'));
  const singleCount=measured.filter(single).length;
  const limited=pts.some(p=>p.airport?.caution||p.signals?.some(k=>k==="MET_FOG"||k==="MET_MOISTURE")) || singleCount>0 || s.canShowAllClear===false || split || route.isMockRoute || mist ||
    h?.partial || !['LIVE','CACHED'].includes(s.warningStatus) || warning ||
    measured.some(p=>p.modelCheck!=='SAME_BAND');
  const confidence=limited?tr('Limited','सीमित'):tr('Models agree','मॉडल सहमत हैं');
  const reason=h?.partial?tr('Incomplete coverage','अधूरा पूर्वानुमान'):
    split?tr('Forecasts differ','पूर्वानुमानों में अंतर'):
    singleCount?tr('Only one visibility forecast at '+singleCount+' of '+pts.length+' checkpoints',
      pts.length+' में से '+singleCount+' स्थानों पर दृश्यता का एक ही पूर्वानुमान'):null;
  const messages=[];
  const has=k=>pts.some(p=>p.signals?.includes(k));
  const near=pts.find(p=>p.airport?.caution)||pts.find(p=>p.airport?.mist)||pts.find(p=>p.airport);
  const air=near?.airport, audit=s.verification;
  const met=pts.filter(p=>p.metCheck).length;
  const showAir=!!air?.caution;
  const adjusted=pts.filter(p=>p.riskAdjustment);
  const context=showAir||has('MET_FOG')||has('MET_MOISTURE');
  const airportDetail=air && <p>{tr('Airport forecast','हवाई अड्डे का पूर्वानुमान')} · {air.station} · {air.km} km {tr('from checkpoint','स्थान से दूर')} · {near.etaIst}
        {air.conditional && tr(' · Temporary or conditional',' · अस्थायी या सशर्त')}
        {air.mist && tr(' · Mist',' · धुंध')}
        {air.metres!=null && <> · {air.atLeast?'≥':'≈'}{air.metres} m</>}
        {' · '}{tr('Airport conditions can differ from the road or railway.','सड़क या रेल मार्ग पर मौसम अलग हो सकता है।')}</p>;
  const headline=warning?tr('Official warning active','आधिकारिक चेतावनी जारी है'):
    has('MET_FOG')||has('MET_MOISTURE')?tr('Local fog possible','स्थानीय कोहरा संभव है'):
    showAir?tr('Reduced visibility possible nearby','आसपास कम दृश्यता संभव है'):
    tr('Humid air and light wind','अधिक नमी और हल्की हवा');
  if(has('COOLING')) messages.push(tr('The forecast shows moist air cooling toward the dew point in light wind.','हल्की हवा में नम हवा का तापमान ओसांक के करीब पहुँच सकता है।'));
  if(mist) messages.push(tr('Mist is forecast near a checkpoint.','मार्ग पर धुंध का अनुमान है।'));
  if(!h) messages.push(tr('Fog risk unknown. Try again later.','कोहरे का जोखिम अज्ञात है। बाद में फिर कोशिश करें।'));
  if(route.isMockRoute) messages.push(tr('Demo route with approximate distances.','डेमो मार्ग की दूरी अनुमानित है।'));
  if(warning) messages.push(tr('Official warning for part of this trip.','यात्रा के कुछ हिस्से के लिए आधिकारिक चेतावनी है।'));
  if(h?.partial) messages.push(tr('Some sections have no fresh forecast.','कुछ हिस्सों का ताज़ा पूर्वानुमान उपलब्ध नहीं है।'));
  if(!['LIVE','CACHED'].includes(s.warningStatus)) messages.push(tr('Official warnings could not be fully checked.','सभी आधिकारिक चेतावनियों की जाँच नहीं हो पाई।'));
  if(pts.some(p=>p.signals?.includes('NEARBY_LOW'))) messages.push(tr('Visibility may drop below 1 km near your arrival time.','पहुँचने के समय के आसपास दृश्यता 1 किमी से कम हो सकती है।'));
  if(!context && (s.forecastAgreement==='CONFLICTING_SOURCES'||s.forecastAgreement==='MOISTURE_CAUTION'))
    messages.push(tr('Local fog is possible even where the forecast looks clear.','साफ़ मौसम के अनुमान के बावजूद कहीं-कहीं कोहरा हो सकता है।'));
  if(split) messages.push(tr('Dark rings mark places where forecasts differ.','काले घेरे उन जगहों पर हैं जहाँ पूर्वानुमान अलग हैं।'));
  if(!messages.length) messages.push(tr('Fog can vary locally. Check again before leaving.','कहीं-कहीं कोहरा हो सकता है। निकलने से पहले फिर जाँचें।'));
  const Icon=warning?AlertTriangle:Info;
  return <section className="mt-4 text-slate-900 dark:text-slate-100">
    <div aria-live="polite">
      {route.isMockRoute && <p className="mb-3 rounded-lg bg-amber-100 p-3 font-semibold text-amber-950">
        {tr('Demo only · Road directions unavailable. The path, distances and times are approximate. Do not use for travel decisions.','केवल डेमो · सड़क मार्ग उपलब्ध नहीं है। रास्ता, दूरी और समय अनुमानित हैं। इनके आधार पर यात्रा का निर्णय न लें।')}
      </p>}
      {(context||warning) && <div className={'mb-3 rounded-lg border-l-4 p-3 text-sm '+(warning?'border-red-600 bg-red-50 text-red-950 dark:bg-red-950 dark:text-red-100':'border-amber-600 bg-amber-50 text-amber-950 dark:bg-amber-950 dark:text-amber-100')}>
        <h3 className="mb-1 flex items-center gap-2 text-lg font-bold"><AlertTriangle size={18}/>{headline}</h3>
        {showAir && <><p>{tr('A nearby airport forecasts possible fog or visibility below 1 km.','पास के हवाई अड्डे पर कोहरा या 1 किमी से कम दृश्यता संभव है।')}</p>{airportDetail}</>}
        {has('MET_FOG')?<p>{tr('MET Norway indicates possible fog along the route.','MET Norway के अनुसार रास्ते में कोहरा संभव है।')}</p>:
         has('MET_MOISTURE') && <p>{tr('MET Norway forecasts high humidity and light wind.','MET Norway के अनुसार नमी अधिक और हवा हल्की हो सकती है।')}</p>}
      </div>}
      {adjusted.length>0 && <details open className="mb-3 rounded-xl border border-amber-400 px-4 py-3 text-sm">
        <summary className="cursor-pointer font-bold">{tr('Why the score changed','अंक क्यों बदले')} · MET Norway · {adjusted.length}/{pts.length}</summary>
        <p className="my-2">{tr('A fog signal or strong formation conditions at arrival set a minimum score of 25 (Moderate). This is a caution rule. Forecast visibility stays unchanged.','आगमन पर कोहरे के संकेत या अनुकूल परिस्थितियों से न्यूनतम अंक 25 (मध्यम) रखे गए। यह सावधानी का नियम है। दृश्यता का अनुमान वही है।')}</p>
        {adjusted.map((p,i)=><div key={i} className="mt-1 border-t border-slate-200 pt-2">
          <strong>{p.distanceKm} km · {p.etaIst} · {p.baseRiskScore} → {p.riskScore}/100</strong>
          <p>{p.riskAdjustment==='MET_FOG'?tr('Forecast fog signal','कोहरे का संकेत'):tr('Moist air and light wind','अधिक नमी और हल्की हवा')}
            {p.humidityPct!=null && <> · {tr('Humidity','नमी')} {p.humidityPct}%</>}
            {p.dewPointSpreadC!=null && <> · {tr('Temperature above dew point','तापमान और ओसांक का अंतर')} {p.dewPointSpreadC}°C</>}
            {p.windSpeedKmh!=null && <> · {tr('Wind','हवा')} {p.windSpeedKmh} km/h</>}
          </p>
        </div>)}
      </details>}
      {h && <p className="mb-2 text-sm">
        {measured.length}/{pts.length} {tr('checkpoints with visibility','स्थानों की दृश्यता मिली')}
        {' · '}{tr('Lowest visibility','न्यूनतम दृश्यता')} {lowest>=1000?(lowest/1000).toFixed(2)+' km':Math.round(lowest)+' m'}
        {!visibility && <> · {tr('Peak model score','अधिकतम मॉडल अंक')} {peak}/100 {tr('(not a probability)','(प्रतिशत नहीं)')}</>}
      </p>}
      {backup>0 && <p className="mb-2 text-sm">
        <a className="underline" href="https://www.weatherapi.com/" target="_blank" rel="noreferrer">WeatherAPI.com</a>
        {' · '}{backup}/{pts.length} {tr('checkpoints use backup forecasts','स्थानों पर वैकल्पिक पूर्वानुमान')}
      </p>}
      {h?.partial && <p className="mb-2 font-semibold">{tr('Partial forecast · Only available sections are shown.','अधूरा पूर्वानुमान · केवल उपलब्ध हिस्से दिखाए गए हैं।')}</p>}
      {h ? <dl className="grid grid-cols-2 gap-x-3 gap-y-3 sm:grid-cols-3">
        <div className="col-span-2 sm:col-span-1"><Metric icon={visibility?Eye:CloudFog}
          label={visibility?tr('Lowest forecast visibility','सबसे कम अनुमानित दृश्यता'):tr('Peak checkpoint risk','स्थान पर अधिकतम जोखिम')}
          value={h.value} tone={visibility?'':limited && h.band===0?'text-slate-800 dark:text-slate-100':colours[h.band]}/></div>
        <Metric icon={MapPin} label={tr('Distance from start','शुरुआत से दूरी')} value={h.location}/>
        <Metric icon={Clock} label={tr('Expected arrival there','वहाँ पहुँचने का समय')} value={h.time}/>
      </dl> : <p className="font-semibold">{tr('No current forecast for this route','इस मार्ग का ताज़ा पूर्वानुमान उपलब्ध नहीं है')}</p>}
      {h && <div className={'mt-3 rounded-lg p-3 text-sm '+(limited?'bg-amber-50 text-amber-950 dark:bg-amber-950 dark:text-amber-100':'bg-slate-100 dark:bg-slate-800')}>
        <strong>{tr('Forecast confidence','पूर्वानुमान पर भरोसा')} · {confidence}</strong>
        {reason && <span> · {reason}</span>}
        {limited && h.band===0 && !visibility && <p>{tr('Local fog may be missed. Check the IMD forecast before leaving.','स्थानीय कोहरा छूट सकता है। निकलने से पहले IMD का पूर्वानुमान देखें।')}</p>}
        <p>{tr('Each point uses your estimated arrival time.','हर स्थान पर पहुँचने के अनुमानित समय का पूर्वानुमान दिखता है।')}</p>
      </div>}
    </div>
    <div className={'mt-3 flex items-start gap-2 rounded-lg px-3 py-2 text-sm '+(warning?'bg-red-50 text-red-900 dark:bg-red-950 dark:text-red-100':'bg-slate-50 text-slate-700 dark:bg-navy-800 dark:text-slate-200')} role={warning?'alert':'status'}>
      <Icon size={16} className="mt-0.5 shrink-0" aria-hidden="true"/>
      <div className="min-w-0 flex-1 break-words">{messages.join(' ')}{' '}
        <a className="font-semibold underline underline-offset-2" href="https://mausam.imd.gov.in/responsive/districtWiseWarning.php" target="_blank" rel="noreferrer">{tr('Check IMD warnings','IMD चेतावनी देखें')}</a>
        {warning && s.officialWarnings?.map((w,i)=>w.headline && <p key={i} className="mt-1 font-medium">{w.headline}</p>)}
      </div>
    </div>
    {s.airportFeed && <details className="mt-3 text-sm leading-6">
      <summary className="cursor-pointer font-semibold text-teal-700 dark:text-teal-300">
        {tr('Weather checks','मौसम की जाँच')} · MET Norway {met}/{Math.min(3,pts.length)} · {air?air.station:tr('No matching airport forecast','हवाई अड्डे का उपयुक्त अनुमान नहीं मिला')}
      </summary>
      <p>{tr('MET Norway checks the start, midpoint and end within 30 minutes of arrival.','MET Norway से शुरुआत, मध्य और अंत में पहुँचने के 30 मिनट के भीतर के अनुमान जाँचे जाते हैं।')}</p>
      {air?(showAir?null:airportDetail):
        <p>{s.airportFeed==='UNAVAILABLE'?tr('Airport feed unavailable.','हवाई अड्डे का डेटा उपलब्ध नहीं है।'):tr('No airport forecast matched within 20 km at arrival.','आगमन के समय 20 किमी के भीतर कोई उपयुक्त अनुमान नहीं मिला।')}</p>}
      {audit && <p>{tr('Server-wide visibility comparisons since restart','सर्वर फिर शुरू होने से अब तक की दृश्यता तुलना')} · {audit.count}
        {audit.count>0 && <> · {tr('Mean absolute error','औसत निरपेक्ष त्रुटि')} {audit.maeM} m
        {audit.lowCount>0 && <> · {tr('Missed cases below 1 km','1 किमी से कम दृश्यता के छूटे मामले')} {audit.misses}/{audit.lowCount}</>}</>}
        {' · '}{tr('Uses later airport reports within 5 km and 15 minutes. Road visibility remains unverified.','5 किमी और 15 मिनट के भीतर की बाद की हवाई अड्डा रिपोर्ट से तुलना। सड़क की दृश्यता की पुष्टि नहीं हुई है।')}</p>}
    </details>}
    <details className="group mt-2 text-xs leading-5 text-slate-600 dark:text-slate-300">
      <summary className="inline-flex cursor-pointer items-center gap-1 py-1 font-semibold text-teal-700 dark:text-teal-300">
        {tr('How this forecast was calculated','यह अनुमान कैसे लगाया गया')}<ChevronDown size={14} className="group-open:rotate-180"/>
      </summary>
      <div className="space-y-1 pt-1">
        <p>{tr('The model uses forecast visibility, humidity, dew point, wind, weather codes and precipitation. Confidence reflects coverage and agreement between sources.','मॉडल दृश्यता, नमी, ओसांक, हवा, मौसम संकेत और वर्षा का उपयोग करता है। भरोसा उपलब्ध डेटा और स्रोतों की सहमति पर निर्भर करता है।')}</p>
        <p>{tr('Each section uses the higher risk and lower visibility at its ends. If several sections tie, the first stretch is shown. These forecasts cannot confirm road conditions.','हर हिस्से के दोनों सिरों में से ज़्यादा जोखिम और कम दृश्यता दिखाई जाती है। बराबर जोखिम होने पर पहला हिस्सा दिखता है। सड़क की वास्तविक स्थिति अलग हो सकती है।')}</p>
        {c && <p>{tr('Locations with both forecasts','दोनों पूर्वानुमान उपलब्ध')} (GFS + IFS) · {c.SAME_BAND+c.SPLIT}/{pts.length} · {tr('Different risk levels or fog signals','अलग जोखिम या कोहरे के संकेत')} · {c.SPLIT} · {tr('One forecast','एक पूर्वानुमान')} · {c.SINGLE}</p>}
        {split && <p>{tr('First difference','पहला अंतर')} · {split.distanceKm} km · GFS {modelValue(split,'GFS')} / IFS {modelValue(split,'IFS')}</p>}
        {!visibility && <p>{riskSummary(route,hi)}</p>}
        <p>{warningDetails(s,hi)}</p>
        <p>{tr('National bulletins may miss local warnings. Select a map point for its forecast.','राष्ट्रीय बुलेटिन में स्थानीय चेतावनियाँ छूट सकती हैं। पूर्वानुमान के लिए नक्शे पर बिंदु चुनें।')}</p>
      </div>
    </details>
  </section>;
}


