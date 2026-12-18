import { CheckForecast } from "./CheckForecast";
import { modelValue, comparisonLabel, pointEvidence, forecastColor, hourlyText } from '../map/forecastLayers';
import { formatIstTime } from '../../utils/istTime';

export function pointColor(p) {
  return forecastColor('risk',p);
}

export function WaypointForecast({route, lang}) {
  const points = route?.points || [];
  if (!points.length) return null;
  const hi = lang === 'hi';
  const labels = hi ? ['दूरी','आगमन (IST)','न्यूनतम दृश्यता','GFS','IFS','तुलना','दृश्यता स्रोत (IST)','जोखिम स्रोत','जोखिम अंक','संकेत','नमी','ओसांक अंतर','हवा','अक्षांश, देशांतर'] :
    ['Distance','Arrival (IST)','Lower ETA visibility','NOAA GFS','ECMWF IFS','Comparison','Visibility source (IST)','Risk source','Model score','Forecast signals','Humidity','Dew-point spread','Wind','Latitude, longitude'];
  const visible = points.map(p=>p.visibilityMeters).filter(Number.isFinite);
  const range = visible.length ? [Math.min(...visible),Math.max(...visible)].map(v=>Math.round(v).toLocaleString('en-IN')).join(' – ')+' m' : '—';
  return <details className="rounded-2xl border border-slate-200 bg-white p-4 text-sm dark:border-navy-700 dark:bg-navy-900">
    <summary className="cursor-pointer font-semibold">
      {hi ? 'मार्ग पर दृश्यता' : 'Visibility along the route'} · {range}
      <span className="ml-3 text-teal-700 dark:text-teal-300">{hi ? 'सभी स्थान देखें' : 'View all waypoints'} ({points.length})</span>
    </summary>
    <p className="my-3 text-xs">{hi ? 'बिंदु मॉडल स्कोर दिखाते हैं। नक्शे का रंग चुनी हुई परत पर निर्भर करता है।' :
      'Weather inputs follow the risk source. Purple dots mark warnings at arrival time. Other dots show model risk. Map colours follow the selected layer. Arrival times are estimates.'}</p>
    <div className="max-h-72 overflow-auto"><table className="w-full whitespace-nowrap text-left text-xs tabular-nums">
      <thead className="sticky top-0 bg-slate-100 dark:bg-navy-800"><tr>{labels.map(l=><th className="p-2" key={l}>{l}</th>)}</tr></thead>
      <tbody>{points.map(p=><tr key={p.index} className="border-b border-slate-200 dark:border-navy-700">
        <td className="p-2"><span className="mr-2 inline-block h-2.5 w-2.5 rounded-full" style={{backgroundColor:pointColor(p)}}/>{p.distanceKm} km</td>
        <td className="p-2">{p.etaIst?.replace(' IST','') || formatIstTime(p.etaIso)}</td>
        <td className="p-2">{p.visibilityMeters == null ? '—' : Math.round(p.visibilityMeters).toLocaleString('en-IN')+' m'}</td>
        <td className="p-2">{modelValue(p,'GFS')}</td>
        <td className="p-2">{modelValue(p,'IFS')}</td>
        <td className={p.modelCheck==='SPLIT'?'p-2 font-semibold text-amber-800 dark:text-amber-300':'p-2'}>{comparisonLabel(p,hi)}</td>
        <td className="p-2">{p.visibilityModel || '—'} · {hourlyText(p)} {p.dataStatus==='STALE_CACHE'?'(stale)':''}</td>
        <td className="p-2">{p.riskModel || '—'}</td>
        <td className="p-2">{p.riskScore == null ? '—' : p.riskScore+'/100'} {p.dataQuality === 'EXACT' ? '' : p.dataQuality}</td>
        <td className="p-2">{pointEvidence(p,hi)}</td>
        <td className="p-2">{p.humidityPct == null ? '—' : p.humidityPct+'%'}</td>
        <td className="p-2">{p.dewPointSpreadC==null?'—':p.dewPointSpreadC+' °C'}</td>
        <td className="p-2">{p.windSpeedKmh==null?'—':p.windSpeedKmh+' km/h'}</td>
        <td className="p-2">{p.lat?.toFixed(4)}, {p.lng?.toFixed(4)}</td>
      </tr>)}</tbody>
    </table></div>
    <CheckForecast points={points} hi={hi}/>
  </details>;
}
