// Applied only in the disposable Render build.
import {readFileSync,writeFileSync} from 'node:fs';
const path='src/pages/PlannerPage.jsx';
const source=readFileSync(path,'utf8').replaceAll('\r\n','\n');
const demo=("import {snapshot} from '../components/planner/SavedTrip';\n"+source)
  .replace('const next = new Date', 'if(Date.parse(preset.trip?.departureIso)>Date.now()) return utcIsoToIstInput(preset.trip.departureIso); const next = new Date')
  .replace(/  useEffect\(\(\) => \{\n    runAnalysis\(\);[^]*?\n  \}, \[\]\);/,'')
  .replace('const [includeAlternatives, setIncludeAlternatives] = useState(true)', 'const [includeAlternatives, setIncludeAlternatives] = useState(!!preset.trip?.alternative)')
  .replace(/  const handleSaveRoute = async[^]*?  const selectedRoute =/, `  const handleSaveRoute = () => {
    try {
      const key='fogshield_public_saved';
      const list=JSON.parse(localStorage.getItem(key)||'[]');
      const id=JSON.stringify([origin.lat,origin.lng,destination.lat,destination.lng]);
      const trip=snapshot(selectedRoute,analysis.departureIso||istInputToUtcIso(departureLocal));
      localStorage.setItem(key, JSON.stringify([{id,origin,destination,trip},...list.filter(r=>r.id!==id)]));
      setSavedNotice(true);
    } catch {setError(lang==='hi'?'सहेजा नहीं जा सका':'Unable to save in this browser.');}
  };
  const selectedRoute =`)
  .replace("t('planner.saveRouteBtn')","lang==='hi'?'मार्ग सहेजें':'Save route'")
  .replace("t('planner.savedSuccess')","lang==='hi'?'इस ब्राउज़र में सहेजा गया।':'Saved in this browser.'");
if(demo.includes('apiClient.createJourney') || demo.includes('    runAnalysis();') || !demo.includes('fogshield_public_saved')) throw Error('Review planner changes');
writeFileSync(path,demo);
const side='src/components/layout/Sidebar.jsx';
writeFileSync(side,readFileSync(side,'utf8').replace('Open-Meteo + AWS SAM','Open-Meteo + WeatherAPI.com').replace('Zero-cost winter travel visibility guidance prototype.','Public demo · Render').replace('lg:static','lg:sticky lg:top-0 lg:h-screen shrink-0 overflow-y-auto'));

// Reject a partial update before publishing a mixed version.
const summary=readFileSync('src/components/map/TripSummary.jsx','utf8');
if(!demo.includes('<FiveDays') || !summary.includes('Early fog outlook') ||
   /Why the score changed|Local fog possible/.test(summary) ||
   !readFileSync('src/App.jsx','utf8').includes('<HazardsPage community')){
  throw new Error('Incomplete FogShield update. Check frontend/src and render_demo in the repository root.');
}
console.log('FogShield build verified: five dates, compact summary, community hazards');
