import {it,expect} from 'vitest';
import {riskShade,riskSummary,forecastColor,unknown,pointEvidence,routeNotice} from '../components/map/forecastLayers';
const a={components:{persistenceScore:42},visibilityMeters:5590,riskScore:10,color:'#059669',humidityPct:80.5,windSpeedKmh:9,dewPointSpreadC:3,fogFormationPotential:'LOW'};
const b={...a,components:{persistenceScore:80},visibilityMeters:4926,fogFormationPotential:'HIGH'};
it('shows visibility variation at equal scores',()=>{
 expect(forecastColor('visibility',a)).not.toBe(forecastColor('visibility',b));
 expect(forecastColor('visibility',a,b)).toBe(forecastColor('visibility',b));
 expect(forecastColor('risk',a,b)).toBe(riskShade(10));
 expect(new Set([4180,5590,7500,10140].map(v=>forecastColor('visibility',{visibilityMeters:v}))).size).toBe(4);
});
it('paints the road with local fog scores on a fixed scale',()=>{
 const pts=[9,10,11,35,61,88,12,10].map((riskScore,i)=>({...a,riskScore,distanceKm:i*8}));
 const colors=pts.slice(1).map((p,i)=>forecastColor('risk',pts[i],p));
 expect(colors).toEqual([10,11,35,61,88,88,12].map(riskShade));
 expect(colors[0]).not.toBe(colors[1]);
 expect(forecastColor('risk',a,{...b,visibilityMeters:null})).toBe(unknown);
 expect(riskSummary({points:pts,segments:[{riskScore:10},{riskScore:88,fromIndex:4,toIndex:5}]},false)).toContain('32–40 km');
});

it('gives precise alerts priority and leaves unrelated segments alone',()=>{
 const hit={...a,warningAtEta:true};
 expect(forecastColor('risk',hit,a)).toBe('#7E22CE');
 expect(forecastColor('risk',a,a)).toBe(riskShade(10));
 expect(forecastColor('risk',{...a,dataStatus:'STALE_CACHE'})).toBe(unknown);
 expect(routeNotice({officialWarningActive:true})).toMatch(/Official alert/);
 expect(routeNotice({warningStatus:'PARTIAL'})).toMatch(/unverified/);
 expect(pointEvidence({...a,signals:['FOG_CODE']})).toMatch(/Fog forecast/);
});
it('summarises forecast fog without applying it to the entire route',()=>{
 const points=[a,{...a,signals:['FOG_CODE'],distanceKm:12}];
 expect(riskSummary({points,segments:[{riskScore:25}]},false)).toContain('Count 1 · First at 12 km');
});
import {hourlyText, warningDetails} from '../components/map/forecastLayers';
it('shows source hours in IST and avoids stale colour',()=>{
 expect(hourlyText({visibilityHours:[{time:'2026-12-18T22:00:00Z',meters:150}]})).toMatch(/3:30.*150 m/);
 expect(forecastColor('visibility',a,{...b,dataStatus:'STALE_CACHE'})).toBe(unknown);
 expect(warningDetails({warningCheck:{candidates:43,read:23,missingArea:2}})).toMatch(/23\/43.*boundaries 2/);
});
import { modelValue, comparisonLabel } from '../components/map/forecastLayers';
it('displays zero visibility, missing values and disagreement separately',()=>{
 const p={modelCheck:'SPLIT',modelForecasts:{GFS:{visibility:0},IFS:{visibility:2800}}};
 expect(modelValue(p,'GFS')).toBe('0 m');
 expect(modelValue(p,'IFS')).toBe('2,800 m');
 expect(modelValue({},'IFS')).toBe('—');
 expect(comparisonLabel(p)).toBe('Models differ');
 expect(comparisonLabel({modelCheck:'SINGLE'},true)).toBe('एक पूर्वानुमान');
});
