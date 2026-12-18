import {useState} from 'react';

const header='latitude,longitude,eta_utc,retrieved_utc,gfs_m,ifs_m,observed_m';
const metres=v=>typeof v==='number' && Number.isFinite(v) && v>=0;
export function forecastCsv(points) {
  const rows=points.filter(p=>['LIVE','CACHED'].includes(p.dataStatus) &&
    Number.isFinite(p.lat) && Number.isFinite(p.lng) && Date.parse(p.etaIso)>Date.parse(p.fetchedAtIso) &&
    ['GFS','IFS'].every(k=>metres(p.modelForecasts?.[k]?.visibility)));
  return [header,...rows.map(p=>[p.lat,p.lng,new Date(p.etaIso).toISOString(),new Date(p.fetchedAtIso).toISOString(),
    p.modelForecasts.GFS.visibility,p.modelForecasts.IFS.visibility,''].join(','))].join('\r\n');
}

export function evaluate(csv) {
  const [first,...rows]=csv.replace(/^\uFEFF/,'').trim().split(/\r?\n/);
  if (first!==header) throw Error('header');
  const metrics=['GFS','IFS','FogShield'].map(name=>({name,n:0,miss:0,falseAlarm:0,error:0}));
  const seen=new Set();
  for(const line of rows) {
    if(!line.trim()) continue;
    const cols=line.split(',').map(v=>v.trim().replace(/^"|"$/g,''));
    if(cols.length!==7) throw Error('columns');
    if(!cols[6]) continue;
    const [lat,lon,eta,retrieved,g,i,o]=cols;
    const key=[lat,lon,eta].join(',');
    if(seen.has(key)||!lat||!lon||!(Math.abs(+lat)<=90 && Math.abs(+lon)<=180)||
       !(Date.parse(eta)>Date.parse(retrieved))||![g,i,o].every(v=>v!=='' && metres(Number(v)))) throw Error('invalid row');
    seen.add(key);
    [+g,+i,Math.min(+g,+i)].forEach((v,j)=>{
      const m=metrics[j];
      m.n++;
      m.error+=Math.abs(v-Number(o));
      if(v>=1000 && +o<1000) m.miss++;
      if(v<1000 && +o>=1000) m.falseAlarm++;
    });
  }
  return metrics;
}

export function CheckForecast({points,hi}) {
  const [results,setResults]=useState(null);
  const csv=forecastCsv(points);
  return <details className="mt-3 border-t border-slate-200 pt-3 text-xs dark:border-navy-700">
    <summary className="cursor-pointer font-semibold">{hi?'दृश्यता पूर्वानुमान की जाँच':'Check visibility against observations'}</summary>
    <p className="my-2">{hi?'CSV में उसी स्थान और समय की माप observed_m में मीटर में भरें। अज्ञात माप खाली रखें। गणना इसी ब्राउज़र में होती है।':'Save both forecasts before travel. Later, fill observed_m in metres for the same location and time, leaving unknowns blank. Select the completed CSV here. Processing stays in your browser. The file contains route coordinates.'}</p>
    <div className="flex flex-wrap gap-3 items-center">
      {csv!==header && <a className="font-semibold text-teal-700 underline dark:text-teal-300" href={'data:text/csv;charset=utf-8,'+encodeURIComponent(csv)} download="fogshield-check.csv">{hi?'CSV सहेजें':'Save paired forecasts (CSV)'}</a>}
      <input aria-label={hi?'भरा CSV चुनें':'Choose completed CSV'} type="file" accept=".csv" onChange={async e=>{
        const f=e.target.files?.[0]; if(!f) return;
        try{if(f.size>2000000) throw Error(); setResults(evaluate(await f.text()));}catch{setResults(false);}
      }}/>
    </div>
    {results===false && <p role="alert">{hi?'CSV जाँचें':'Check CSV columns, dates, duplicate points and numeric values.'}</p>}
    {results && <div role="status" className="mt-2">
      <p>{hi?'मिलान':'Matched samples'} · {results[0].n} · {hi?'दृश्यता सीमा':'Visibility threshold'} &lt; 1 km</p>
      {results[0].n>0 && results.map(r=><p key={r.name}><b>{r.name}</b> · {hi?'औसत निरपेक्ष त्रुटि':'Mean absolute error'} {Math.round(r.error/r.n)} m · {hi?'चूके':'Misses'} {r.miss} · {hi?'गलत अलार्म':'False alarms'} {r.falseAlarm}</p>)}
    </div>}
  </details>;
}
