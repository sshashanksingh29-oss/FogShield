import {utcIsoToIstInput} from '../../utils/istTime';

export function labelFor(code,hi){
  const labels={
    POSSIBLE:['Fog possible','कोहरा संभव'],
    WEAK:['Few fog signs','कोहरे के संकेत कम'],
    UNCERTAIN:['Uncertain','अनिश्चित'],
    MISSING:['Unavailable','उपलब्ध नहीं']
  };
  return (labels[code]||labels.MISSING)[hi?1:0];
}

export function FiveDays({hi,date,days,onPick,disabled}){
  const list=days?.length?days:Array.from({length:5},(_,i)=>({
    date:utcIsoToIstInput(new Date(Date.now()+86400000*(i+1)).toISOString()).slice(0,10)
  }));
  return <div className="my-3 text-sm text-slate-800 dark:text-slate-100">
    <p className="mb-2 font-semibold">{days?.length?(hi?'पाँच दिन का प्रारंभिक अनुमान':'Five-day outlook'):(hi?'अगले पाँच दिन':'Next five days')}</p>
    <div className="grid grid-cols-5 gap-1 sm:gap-2">
      {list.map(d=>{
        const active=d.date===date;
        const day=new Date(d.date+'T12:00:00+05:30');
        const fmt=options=>day.toLocaleDateString(hi?'hi-IN':'en-GB',{timeZone:'Asia/Kolkata',...options});
        return <button type="button" key={d.date} disabled={disabled} aria-pressed={active}
          onClick={()=>onPick(d)} className={'rounded-xl border px-0.5 py-2 text-center text-xs sm:text-sm '+(active?'border-teal-700 bg-teal-700 text-white':'border-slate-300 bg-white hover:border-teal-600 dark:bg-navy-800 dark:border-navy-700')}>
          <span className="block">{fmt({weekday:'short'})}</span>
          <strong className="block">{fmt({day:'numeric',month:'short'})}</strong>
          {d.outlook&&<span className={'mt-1 block text-[11px] leading-tight sm:text-xs '+(!active&&d.outlook==='POSSIBLE'?'font-bold text-amber-800 dark:text-amber-300':'')}>{labelFor(d.outlook,hi)}</span>}
        </button>
      })}
    </div>
    {days?.length>0&&<p className="mt-1 text-xs">{hi?'चुने हुए समय पर मार्ग की शुरुआत, बीच और अंत का अनुमान। विस्तृत जाँच के लिए तारीख चुनें।':'Early signs at the start, middle and end for this departure time. Select a date for a full check.'}</p>}
  </div>
}
