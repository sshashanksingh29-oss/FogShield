import {options} from '../components/hazards/hazardOptions';
import {CloudFog, Car, Construction, CircleDot, Waves, Ban} from 'lucide-react';
import { useEffect, useState, useRef } from 'react';
import { Plus } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useLanguage } from '../context/LanguageContext';
import { apiClient } from '../services/apiClient';
import { ErrorBanner } from '../components/common/ErrorBanner';
import { HazardCard } from '../components/hazards/HazardCard';
import { HazardReportModal } from '../components/hazards/HazardReportModal';

export function HazardsPage({community=false}) {
  const { t,lang } = useLanguage();
  const { isAuthenticated, loginDemo } = useAuth();
  const [hazards, setHazards] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [modalOpen, setModalOpen] = useState(false);

  const serial=useRef(0);
  const hi=lang==='hi';
  const [posted, setPosted]=useState(false);
  const loadHazards = async () => {
    const id=++serial.current;
    setError('');
    try {
      const res = await apiClient.listHazards();
      if(id===serial.current) setHazards(res.hazards || []);
    } catch (err) {
      if(id===serial.current) setError(err.message || 'Unable to load hazards.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHazards();
    if(community){
      const timer=setInterval(loadHazards,30000);
      return ()=>{clearInterval(timer); serial.current++};
    }
  }, [community]);

  const [more,expand]=useState(false);
  const [initialType,pick]=useState('DENSE_FOG');
  const openReport = (code='DENSE_FOG') => {
    pick(code);
    setPosted(false);
    if (!community && !isAuthenticated) loginDemo();
    setModalOpen(true);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold text-navy-900 dark:text-white">
            {t('hazards.title')}
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
            {community?(hi?'यात्रियों की अपुष्ट रिपोर्ट। अधिकतम 6 घंटे तक दिखाई देंगी।':'Unverified traveller reports · Visible for up to 6 hours.'):t('hazards.subtitle')}
          </p>
        </div>
        <button
          type="button"
          onClick={()=>openReport()}
          className="inline-flex items-center gap-2 rounded-xl bg-tealbrand-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-tealbrand-700"
        >
          <Plus className="h-4 w-4" />
          <span>{t('hazards.reportBtn')}</span>
        </button>
      </div>

      <section aria-labelledby="quick-report">
        <h2 id="quick-report" className="mb-3 font-semibold">{hi?'आपने क्या देखा?':'What did you see?'}</h2>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6">
          {options.slice(0,more?options.length:6).map(([code,en,hindi],i)=>{
            const Icon=[CloudFog,Car,Construction,CircleDot,Waves,Ban][i] || Plus;
            return <button key={code} type="button" onClick={()=>openReport(code)}
              className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white p-3 text-left text-sm font-semibold hover:border-teal-600 hover:bg-teal-50 dark:border-navy-700 dark:bg-navy-900 dark:hover:bg-navy-800">
              <Icon aria-hidden="true" size={19} className="shrink-0 text-teal-700 dark:text-teal-300"/>{hi?hindi:en}
            </button>
          })}
        </div>
        <button type="button" className="mt-2 text-sm font-semibold text-teal-700 underline dark:text-teal-300" aria-expanded={more} onClick={()=>expand(!more)}>{more?(hi?'कम दिखाएँ':'Show fewer'):(hi?'अन्य खतरे देखें':'More hazard types')}</button>
      </section>
      {posted&&<p role="status" className="text-sm font-semibold text-teal-700 dark:text-teal-300">{hi?'रिपोर्ट साझा हो गई।':'Report shared with the community.'}</p>}
      <ErrorBanner message={error} onRetry={loadHazards} />

      {loading ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          <div className="h-40 animate-pulse rounded-2xl bg-slate-200 dark:bg-navy-800" />
          <div className="h-40 animate-pulse rounded-2xl bg-slate-200 dark:bg-navy-800" />
        </div>
      ) : hazards.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500 dark:border-navy-700 dark:bg-navy-900 dark:text-slate-400">
          {community?(hi?'अभी कोई रिपोर्ट उपलब्ध नहीं है।':'No recent community reports.'):t('hazards.empty')}
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {hazards.map((hz) => (
            <HazardCard key={hz.hazardId} hazard={hz} />
          ))}
        </div>
      )}

      {modalOpen && <HazardReportModal initialType={initialType} community={community}
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onCreated={(created) => {serial.current++;setLoading(false);setError('');setPosted(community);setHazards(prev=>[created,...prev.filter(r=>r.hazardId!==created.hazardId)])}}
      />}
    </div>
  );
}
