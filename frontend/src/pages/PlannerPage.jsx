import {FiveDays} from '../components/planner/FiveDays';
import { TrainPlanner } from '../components/planner/TrainPlanner';
import { Car, TrainFront } from 'lucide-react';
import { WaypointForecast } from '../components/planner/WaypointForecast';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { BookmarkPlus, CheckCircle2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useLanguage } from '../context/LanguageContext';
import { apiClient } from '../services/apiClient';
import { WINTER_CORRIDOR_PRESETS } from '../services/mockData';
import { istInputToUtcIso, utcIsoToIstInput } from '../utils/istTime';
import { ErrorBanner } from '../components/common/ErrorBanner';
import { LoadingSkeleton } from '../components/common/LoadingSkeleton';
import { SafetyDisclaimer } from '../components/common/SafetyDisclaimer';
import { RouteMap } from '../components/map/RouteMap';
import { DepartureWindowCompare } from '../components/planner/DepartureWindowCompare';
import { FogRiskBreakdown } from '../components/planner/FogRiskBreakdown';
import { JourneySearchForm } from '../components/planner/JourneySearchForm';
import { RouteComparisonList } from '../components/planner/RouteComparisonList';
import { VisibilityChart } from '../components/planner/VisibilityChart';

export function PlannerPage() {
  const {lang} = useLanguage();
  const [train,setTrain] = useState(false);
  return <div className="space-y-4">
    <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 dark:border-navy-700 dark:bg-navy-900">
      {[Car,TrainFront].map((Icon,index)=><button key={index} type="button" aria-pressed={train===Boolean(index)}
        onClick={()=>setTrain(Boolean(index))}
        className={'flex items-center gap-2 rounded-lg px-5 py-2 text-sm font-semibold '+(train===Boolean(index)?'bg-teal-700 text-white':'text-slate-600 dark:text-slate-200')}>
        <Icon size={17}/>{(lang==='hi'?['सड़क','ट्रेन']:['Road','Train'])[index]}
      </button>)}
    </div>
    {train?<TrainPlanner lang={lang}/>:<RoadPlanner/>}
  </div>;
}

function RoadPlanner() {
  const { t, lang } = useLanguage();
  const { isAuthenticated, loginDemo } = useAuth();
  const location = useLocation();
  const preset = location.state?.preset || WINTER_CORRIDOR_PRESETS[0];

  const [origin, setOrigin] = useState(preset.origin);
  const [destination, setDestination] = useState(preset.destination);
  const [departureLocal, setDepartureLocal] = useState(() => {
    const next = new Date(Date.now() + 3600 * 1000);
    next.setMinutes(0, 0, 0);
    return utcIsoToIstInput(next.toISOString());
  });
  const [includeAlternatives, setIncludeAlternatives] = useState(true);
  const [analysis, setAnalysis] = useState(null);
  const [selectedRouteId, setSelectedRouteId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [savedNotice, setSavedNotice] = useState(false);

  const [comparison,setComparison] = useState('');
  const revision = useRef(0);
  function resetResult() {
    revision.current++;
    setAnalysis(null);
    setSavedNotice(false); setComparison('');
    setLoading(false);
    setError('');
  }
  const edit = setter => value => { resetResult(); setter(value); };

  const runAnalysis = useCallback(
    async (customIso = null) => {
      if (!origin || !destination || origin.draft || destination.draft ||
          (origin.lat === destination.lat && origin.lng === destination.lng)) return;
      const id = ++revision.current;
      setAnalysis(null);
      setLoading(true);
      setError('');
      setSavedNotice(false); setComparison('');
      try {
        const depIso = customIso || istInputToUtcIso(departureLocal);
        const request={origin,destination,departureIso:depIso,includeAlternatives};
        const res=await apiClient.analyzeRoute(includeAlternatives?{...request,phase:'main'}:request);
        if (revision.current !== id) return;
        setAnalysis(res);
        setSelectedRouteId(res.routes?.[0]?.routeId || null);
        if(includeAlternatives && res.additionalRoutes){
          setLoading(false);
          setComparison('loading');
          try {
            const other=await apiClient.analyzeRoute({...request,phase:'other'});
            if(revision.current!==id) return;
            if(other.routes?.length){
              setAnalysis({...res,routes:[...res.routes,...other.routes],
                hazardsOnCorridor:[...new Map([...(res.hazardsOnCorridor||[]),...(other.hazardsOnCorridor||[])].map(h=>[h.hazardId||JSON.stringify(h),h])).values()]});
              setComparison('');
            } else setComparison('failed');
          } catch {
            if(revision.current===id) setComparison('failed');
          }
        }
      } catch (err) {
        if (revision.current !== id) return;
        setError(err.message || 'Unable to analyze route.');
      } finally {
        if (revision.current === id) setLoading(false);
      }
    },
    [origin, destination, departureLocal, includeAlternatives]
  );

  useEffect(() => {
    runAnalysis();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSwap = () => {
    resetResult();
    setOrigin(destination);
    setDestination(origin);
  };

  const handlePickDeparture = (iso) => {
    setDepartureLocal(utcIsoToIstInput(iso));
    runAnalysis(iso);
  };

  const handleSaveRoute = async () => {
    if (!analysis?.routes?.length) return;
    if (!isAuthenticated) {
      loginDemo();
    }
    const activeRoute =
      analysis.routes.find((r) => r.routeId === selectedRouteId) || analysis.routes[0];
    try {
      await apiClient.createJourney({
        origin,
        destination,
        departureIso: analysis.departureIso,
        isSavedRoute: true,
        alertsEnabled: true,
        routeLabel: `${origin.label} → ${destination.label}`,
        latestRiskScore: activeRoute.summary?.peakRiskScore,
        latestRiskBand: activeRoute.summary?.band || 'UNKNOWN',
      });
      setSavedNotice(true);
    } catch (err) {
      setError(err.message || 'Failed to save route.');
    }
  };

  const selectedRoute =
    analysis?.routes?.find((r) => r.routeId === selectedRouteId) ||
    analysis?.routes?.[0] ||
    null;



  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold text-navy-900 dark:text-white">
            {t('planner.title')}
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
            {t('planner.subtitle')}
          </p>
        </div>

        {analysis && (
          <button
            type="button"
            onClick={handleSaveRoute}
            className="inline-flex items-center gap-2 rounded-xl border border-tealbrand-600 bg-white px-4 py-2 text-xs font-semibold text-tealbrand-700 transition hover:bg-tealbrand-500/10 dark:border-tealbrand-400 dark:bg-navy-900 dark:text-tealbrand-400"
          >
            <BookmarkPlus className="h-4 w-4" />
            <span>{t('planner.saveRouteBtn')}</span>
          </button>
        )}
      </div>

      {savedNotice && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300">
          <CheckCircle2 className="h-4 w-4" />
          <span>{t('planner.savedSuccess')}</span>
        </div>
      )}

      <JourneySearchForm
        origin={origin}
        destination={destination}
        departureLocal={departureLocal}
        includeAlternatives={includeAlternatives}
        loading={loading}
        onChangeOrigin={edit(setOrigin)}
        onChangeDestination={edit(setDestination)}
        onChangeDeparture={edit(setDepartureLocal)}
        onToggleAlternatives={edit(setIncludeAlternatives)}
        onSwap={handleSwap}
        onSubmit={() => runAnalysis()}
      />

      <FiveDays hi={lang==='hi'} date={departureLocal.slice(0,10)} days={selectedRoute?.summary?.days}
        disabled={loading} onPick={d=>{
          const local=d.date+'T'+(departureLocal.slice(11,16)||'05:00');
          if(analysis) handlePickDeparture(istInputToUtcIso(local));
          else edit(setDepartureLocal)(local);
        }}/>
      <ErrorBanner message={error} onRetry={() => runAnalysis()} retryLabel={t('common.retry')} />

      {loading && <LoadingSkeleton label={t('common.loading')} />}

      {!loading && analysis && (
        <div className="space-y-6">
          {comparison && <p role="status" className="text-sm">{comparison==='loading'
            ? (lang==='hi'?'वैकल्पिक मार्ग की जाँच हो रही है…':'Checking the alternative route…')
            : (lang==='hi'?'वैकल्पिक मार्ग उपलब्ध नहीं है।':'Alternative unavailable. Showing the main route.')}</p>}
          <RouteMap
            routes={analysis.routes}
            selectedRouteId={selectedRouteId}
            hazards={analysis.hazardsOnCorridor || []}
            onSelectRoute={setSelectedRouteId}
          />


          {analysis.routes.length>1 && <RouteComparisonList
            routes={analysis.routes}
            selectedRouteId={selectedRouteId}
            onSelect={setSelectedRouteId}
          />}

          {selectedRoute?.points?.some(p=>Number.isFinite(p.visibilityMeters))&&<details>
            <summary className="cursor-pointer font-semibold text-teal-700 dark:text-teal-300">{lang==='hi'?'मार्ग का विवरण':'Route details'}</summary>
            <WaypointForecast route={selectedRoute} lang={lang} />
            <VisibilityChart points={selectedRoute.points} />
          </details>}

          {selectedRoute?.isPrimary && !selectedRoute.isMockRoute &&
            selectedRoute.points?.length > 0 && selectedRoute.points.every(p =>
              ['LIVE','CACHED'].includes(p.dataStatus) && Number.isFinite(p.visibilityMeters)) && <DepartureWindowCompare
            windows={analysis.departureComparison || []}
            recommended={analysis.recommendedDeparture}
            onPickDepartureIso={handlePickDeparture}
          />}

          <SafetyDisclaimer customText={analysis.disclaimer} />
        </div>
      )}
    </div>
  );
}
