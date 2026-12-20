import {SavedTrip} from './components/planner/SavedTrip';
import {HazardsPage} from './pages/HazardsPage';
import {useState} from 'react';
import {BrowserRouter,Link,Routes,Route} from 'react-router-dom';
import {Menu,ArrowRight} from 'lucide-react';
import {AuthProvider} from './context/AuthContext';
import {LanguageProvider,useLanguage} from './context/LanguageContext';
import {ThemeProvider,useTheme} from './context/ThemeContext';
import {Sidebar} from './components/layout/Sidebar';
import {PlannerPage} from './pages/PlannerPage';
import {WINTER_CORRIDOR_PRESETS} from './services/mockData';

const card='rounded-2xl border border-slate-200 bg-white p-5 dark:border-navy-700 dark:bg-navy-900';
const action='inline-flex items-center gap-2 rounded-xl bg-teal-700 px-4 py-3 text-sm font-semibold text-white hover:bg-teal-800';
function List({notes=false, dashboard=false}){
  const {lang,t}=useLanguage();
  const tr=(a,b)=>lang==='hi'?b:a;
  const key=notes?'fogshield_public_notes':'fogshield_public_saved';
  const [items,set]=useState(()=>{try{return JSON.parse(localStorage.getItem(key)||'[]')}catch{return []}});
  const [error,fail]=useState(false);
  function update(next){
    try{localStorage.setItem(key,JSON.stringify(next));set(next);fail(false);return true}
    catch{fail(true);return false}
  }
  return <section className="space-y-4">
    <h1 className="text-2xl font-bold">{t(notes?'nav.hazards':dashboard?'nav.dashboard':'nav.saved')}</h1>
    {dashboard && <div className="grid gap-4 sm:grid-cols-2">
      <Link className={card} to="/saved">{t('nav.saved')} · {items.length}</Link>
      <Link className={card} to="/hazards">{t('nav.hazards')} · {tr('Community reports','सामुदायिक रिपोर्ट')}</Link>
    </div>}
    {!notes&&items.length>0&&<p className="text-sm">{tr('Saved forecasts can change. Recheck before travelling.','सहेजे अनुमान बदल सकते हैं। यात्रा से पहले फिर जाँचें।')}</p>}
    <p>{tr('Saved only in this browser. No account sync or alerts.','केवल इस ब्राउज़र में सहेजा जाता है। सिंक या अलर्ट उपलब्ध नहीं हैं।')}</p>
    {notes ? <form className={card+' space-y-3'} onSubmit={e=>{
      e.preventDefault();const field=e.currentTarget.elements.note;
      if(field.value.trim() && update([{id:Date.now(),text:field.value.trim()},...items])) field.value='';
    }}>
      <p>{tr('These notes stay private.','ये नोट्स निजी हैं।')}</p>
      <label className="block">{tr('Location and hazard','स्थान और खतरा')}
        <input name="note" required maxLength={250} className="mt-2 block w-full rounded-lg border bg-transparent p-3"/>
      </label>
      <button className={action}>{tr('Add note','नोट जोड़ें')}</button>
    </form> : <>
      <Link to="/planner" className={action}>{t('nav.planner')} <ArrowRight size={16}/></Link>
      {!items.length && <p className={card}>{tr('No saved routes yet. Analyze a road trip and choose Save route.','अभी कोई सहेजा मार्ग नहीं। सड़क यात्रा का विश्लेषण करके मार्ग सहेजें।')}</p>}
    </>}
    {error && <p role="alert">{tr('Browser storage unavailable.','ब्राउज़र में सहेज नहीं सकते।')}</p>}
    {items.map(r=>notes?<div key={r.id} className={card+' flex flex-wrap items-center justify-between gap-3 break-words'}>
      <p className="min-w-0">{r.text} · {new Date(r.id).toLocaleString()}</p>
      <button className="text-sm underline" onClick={()=>update(items.filter(x=>x.id!==r.id))}>{t('common.delete')}</button>
    </div>:<SavedTrip key={r.id} item={r} hi={lang==='hi'}
      onRemove={dashboard?null:()=>update(items.filter(x=>x.id!==r.id))}
      onUpdate={dashboard?null:next=>{
        const latest=JSON.parse(localStorage.getItem(key)||'[]');
        update(latest.map(x=>x.id===next.id?next:x));
      }}/>)}
  </section>
}
function Demo(){
  const [open,setOpen]=useState(false);
  const {lang,t,toggleLang}=useLanguage();
  const {theme,toggleTheme}=useTheme();
  const hi=lang==='hi';
  return <div className="flex min-h-screen bg-slate-50 text-slate-900 dark:bg-navy-950 dark:text-slate-100">
    <Sidebar open={open} onClose={()=>setOpen(false)}/>
    <main className="mx-auto w-full min-w-0 max-w-7xl flex-1 p-4 lg:p-8">
      <header className="mb-5 flex flex-wrap items-center gap-3 border-b border-slate-300 pb-4">
        <button aria-label="Menu" aria-expanded={open} className="lg:hidden" onClick={()=>setOpen(true)}><Menu/></button>
        <span className="mr-auto font-bold text-teal-700 dark:text-teal-300">FogShield</span>
        <button onClick={toggleLang}>EN / हिन्दी</button>
        <button onClick={toggleTheme}>{t(theme==='dark'?'common.themeLight':'common.themeDark')}</button>
      </header>
      <p className="mb-5 text-sm">{hi?'सार्वजनिक डेमो · यात्रा से पहले आधिकारिक चेतावनी देखें।':'Public demo · Forecasts are estimates. Check official warnings before travel.'}</p>
      <Routes>
        <Route path="/" element={<section className="space-y-6">
          <div className="rounded-3xl bg-navy-900 p-7 text-white sm:p-10">
            <p className="mb-3 text-teal-300">{t('nav.home')}</p>
            <h1 className="mb-4 text-3xl font-bold">{t('tagline')}</h1>
            <p className="mb-6">{hi?'सड़क और ट्रेन यात्रा के लिए कोहरे और दृश्यता का अनुमान देखें।':'Check forecast visibility and fog risk for road and train journeys.'}</p>
            <Link className={action} to="/planner">{t('landing.ctaPrimary')} <ArrowRight size={16}/></Link>
          </div>
          <h2 className="text-xl font-semibold">{t('landing.presetHeading')}</h2>
          <div className="grid gap-4 sm:grid-cols-2">{WINTER_CORRIDOR_PRESETS.slice(0,3).map(p=>
            <Link key={p.id} className={card+' font-semibold hover:border-teal-600'} to="/planner" state={{preset:p}}>{p.title}</Link>)}</div>
        </section>}/>
        <Route path="/planner" element={<PlannerPage/>}/>
        <Route path="/dashboard" element={<List dashboard/>}/>
        <Route path="/saved" element={<List/>}/>
        <Route path="/hazards" element={<><HazardsPage community/><details className="mt-6 text-sm"><summary className="cursor-pointer">{lang==='hi'?'मेरे निजी नोट्स':'My private notes'}</summary><List key="notes" notes/></details></>}/>
      </Routes>
      <footer className="mt-6 text-xs">Routing via OSRM and <a className="underline" href="https://routing.openstreetmap.de/about.html">FOSSGIS</a>
        {' · '}<a className="underline" href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>
        {' · '}<a className="underline" href="https://www.openstreetmap.org/fixthemap">Fix the map</a>
        {' · '}<a className="underline" href="https://www.weatherapi.com/">WeatherAPI.com</a></footer>
    </main>
  </div>
}
export default function App(){
  return <ThemeProvider><LanguageProvider><AuthProvider><BrowserRouter><Demo/></BrowserRouter></AuthProvider></LanguageProvider></ThemeProvider>
}
