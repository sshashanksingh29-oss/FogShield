import { formatIstTime } from '../../utils/istTime';
export const unknown = '#64748B';
const visibility = [
  [200,'#b91c1c','<200 m'], [500,'#ea580c','200–<500 m'],
  [1000,'#ca8a04','500 m–<1 km'], [3000,'#334155','1–<3 km'],
  [5000,'#1e40af','3–<5 km'], [7000,'#0284c7','5–<7 km'],
  [9000,'#0d9488','7–<9 km'], [Infinity,'#22c55e','≥9 km']
];
// Fixed colours across journeys. Never stretch a route's lowest and highest
// scores to the full scale, which would exaggerate small differences.
function blend(lo,hi,start,end,score) {
  const t=Math.min(1,(score-lo)/(hi-lo));
  return '#'+[1,3,5].map(i=>{
    const a=parseInt(start.slice(i,i+2),16);
    const b=parseInt(end.slice(i,i+2),16);
    return Math.round(a+(b-a)*t).toString(16).padStart(2,'0');
  }).join('');
}

const riskScale = [
  [0,25,'#16428b','#17b39d'], [25,50,'#efbf14','#ce7900'],
  [50,75,'#ff7722','#cf4010'], [75,100,'#de2237','#74071f']
];

export function riskShade(score) {
  if (!Number.isFinite(score) || score<0 || score>100) return unknown;
  const [lo,hi,start,end]=riskScale[Math.min(3,Math.floor(score/25))];
  return blend(lo,hi,start,end,score);
}

export function riskSummary(route,hi) {
  const segments=route?.segments || [];
  const valid=segments.filter(s=>Number.isFinite(s.riskScore));
  if (!valid.length) return hi?'डेटा उपलब्ध नहीं':'No complete segment forecasts';
  const values=valid.map(s=>s.riskScore);
  const low=Math.min(...values), high=Math.max(...values);
  const range=low===high?String(low):low+'–'+high;
  const parts=[(hi?'खंडों के अंक ':'Section scores ')+range+'/100'];
  const fog=(route?.points||[]).filter(p=>p.signals?.includes('FOG_CODE'));
  if (fog.length) parts.unshift((hi?'कोहरे का पूर्वानुमान · स्थानों की संख्या ':'Fog forecast at checkpoints · Count ')+fog.length+(hi?' · पहला स्थान ':' · First at ')+fog[0].distanceKm+' km');
  if (low===high) parts.push(hi?'सभी उपलब्ध खंडों के अंक समान हैं':'All scored sections have the same score');
  if (low!==high) {
    const peak=valid.find(s=>s.riskScore===high);
    const a=route.points[peak.fromIndex], b=route.points[peak.toIndex];
    parts.push((hi?'अधिकतम अंक वाला खंड ':'Peak section ')+a.distanceKm+'–'+b.distanceKm+' km');
  }
  if (valid.length<segments.length) parts.push((hi?'अधूरे खंड ':'Incomplete sections ')+(segments.length-valid.length));
  return parts.join(' · ');
}

export function legend(layer,hi) {
  if (layer==='visibility') return visibility.map(([,color,label])=>[color,label]);
  const labels = hi ? ['कम','मध्यम','उच्च','गंभीर'] : ['Low','Moderate','High','Severe'];
  return riskScale.map(([lo,high,a,b],i)=>[
    'linear-gradient(90deg,'+a+','+b+')',labels[i]+' '+lo+(i===3?'–':'–<')+high]);
}

export const limitedColor = '#B34679';
export const single = p => p.modelCheck==='SINGLE' || p.visibilityModel==='WeatherAPI.com';
export const limitedLow = p => !p.warningAtEta && Number.isFinite(p.riskScore) && p.riskScore<25 &&
  Number.isFinite(p.visibilityMeters) && !['STALE_CACHE','UNAVAILABLE','OUT_OF_RANGE'].includes(p.dataStatus) &&
  (single(p) || p.modelCheck==='SPLIT' || p.signals?.some(k=>['MIST','MET_FOG','MET_MOISTURE','AIRPORT_CAUTION'].includes(k)));

export function forecastColor(layer,a,b=a) {
  if (!a || !b) return unknown;
  const pair=[a,b];
  if (layer==='visibility') {
    if (pair.some(p=>p.dataStatus==='STALE_CACHE')) return unknown;
    const values=pair.map(p=>p.visibilityMeters);
    if (!values.every(v=>Number.isFinite(v)&&v>=0)) return unknown;
    const min=Math.min(...values);
    return visibility.find(([limit])=>min<limit)[1];
  }
  if (pair.some(p=>p.warningAtEta)) return '#7E22CE';
  if (pair.some(p=>['STALE_CACHE','UNAVAILABLE','OUT_OF_RANGE'].includes(p.dataStatus) || !Number.isFinite(p.visibilityMeters) || !Number.isFinite(p.riskScore))) return unknown;
  if (Math.max(a.riskScore,b.riskScore)<25 && pair.some(limitedLow)) return limitedColor;
  return riskShade(Math.max(a.riskScore,b.riskScore));
}

export function pointEvidence(p,hi=false) {
  const words=[];
  if (limitedLow(p)) words.push(hi?'सीमित भरोसा':'Limited confidence');
  if (p.warningAtEta) words.push(hi?'आधिकारिक चेतावनी':'Official warning at ETA');
  if (p.riskAdjustment) words.push(hi?'MET Norway सावधानी नियम लागू':'MET Norway caution rule applied');
  if (p.signals?.includes('COOLING')) words.push(hi?'तापमान ओसांक के करीब आ रहा है':'Cooling toward the dew point');
  if (p.signals?.includes('MET_FOG')) words.push(hi?'MET Norway में कोहरे का संकेत':'MET Norway indicates possible fog');
  if (p.signals?.includes('MET_MOISTURE')) words.push(hi?'MET Norway में अधिक नमी और हल्की हवा':'MET Norway forecasts humid, calm conditions');
  if (p.signals?.includes('AIRPORT_CAUTION')) words.push(hi?'नज़दीकी हवाई अड्डे पर कोहरा या कम दृश्यता संभव':'Possible fog or reduced visibility at a nearby airport');
  if (p.signals?.includes('MIST')) words.push(hi?'धुंध का अनुमान':'Mist forecast near ETA');
  if (p.signals?.includes('FOG_CODE')) words.push(hi?'कोहरे का पूर्वानुमान':'Fog forecast near ETA');
  if (p.signals?.includes('REDUCED_VISIBILITY')) words.push(hi?'कम दृश्यता':'Reduced visibility');
  if (p.signals?.includes('NEARBY_LOW')) words.push(hi?'पास के घंटे में दृश्यता 1 किमी से कम':'Adjacent hour below 1 km');
  if (p.signals?.includes('MOISTURE')) words.push(hi?'नमी और हल्की हवा':'Moisture and wind signal');
  if (p.dataStatus==='STALE_CACHE') words.push(hi?'पुराना डेटा':'Stale forecast');
  if (p.visibilityMeters==null) words.push(hi?'दृश्यता अज्ञात':'Visibility unknown');
  return words.join(' · ') || '—';
}

export function routeNotice(s={},hi=false) {
  if (s.officialWarningActive) return hi?'आधिकारिक चेतावनी · समय और क्षेत्र देखें':'Official alert overlaps this trip · Check the affected area and time';
  if (s.dataStatus==='STALE_CACHE'||s.dataStatus==='PARTIAL'||s.band==='UNKNOWN')
    return hi?'पूर्वानुमान अधूरा या पुराना है':'Forecast incomplete or stale';
  if (s.forecastAgreement==='CONFLICTING_SOURCES') return hi?'स्रोतों में अंतर · कोहरा संभव':'Conflicting reports · Fog possible';
  if (s.forecastAgreement==='MOISTURE_CAUTION') return hi?'कोहरा संभव · स्थानीय स्थिति जाँचें':'Conditions may favour fog · Check local conditions';
  if (!['LIVE','CACHED'].includes(s.warningStatus)) return hi?'चेतावनी जाँच अधूरी · केवल मॉडल का अनुमान':'Warnings unverified · Model estimate only';
  if (s.canShowAllClear===false) return hi?'सावधानी · मॉडल का अनुमान':'Caution · Model estimate';
  return hi?'स्थानीय कोहरा संभव':'Local fog remains possible';
}

export function hourlyText(p) {
  return (p.visibilityHours||[]).map(h=>formatIstTime(h.time)+' · '+(Number.isFinite(h.meters)?Math.round(h.meters).toLocaleString('en-IN')+' m':'—')).join(' / ') || '—';
}

export function warningDetails(s={},hi=false) {
  const c=s.warningCheck;
  if (!c) return '';
  if (c.error) return (hi?'SACHET फ़ीड नहीं मिली':'SACHET feed unavailable')+' ('+c.error+')';
  if (!Number.isFinite(c.candidates)) return '';
  const read=c.read+'/'+c.candidates;
  return (hi?'SACHET · देशभर के कोहरे के बुलेटिन पढ़े ':'SACHET · National fog bulletins read ')+read+
    (c.missingArea?(hi?' · सीमा उपलब्ध नहीं ':' · Missing area boundaries ')+c.missingArea:'')+
    (s.warningStatus==='CACHED'?(hi?' · कैश':' · Cached'):'');
}

export function modelValue(p,name) {
  const m=p.modelForecasts?.[name];
  return Number.isFinite(m?.visibility) ? Math.round(m.visibility).toLocaleString('en-IN')+' m' : '—';
}

export function comparisonLabel(p,hi=false) {
  const labels={
    SPLIT:hi?'मॉडल में अंतर':'Models differ',
    SAME_BAND:hi?'समान श्रेणी':'Same bands',
    SINGLE:hi?'एक पूर्वानुमान':'Single forecast',
    STALE:hi?'पुराना डेटा':'Stale',
    MISSING:hi?'डेटा नहीं':'Missing'
  };
  return labels[p.modelCheck] || '';
}
