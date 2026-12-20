import {it,expect} from 'vitest';
import {render,screen} from '@testing-library/react';
import {TripSummary} from '../components/map/TripSummary';
import {forecastColor,single,riskShade,unknown} from '../components/map/forecastLayers';
const pt={distanceKm:0,visibilityMeters:3280,riskScore:6.6,dataStatus:'LIVE',modelCheck:'SINGLE',visibilityModel:'WeatherAPI.com'};
it('separates the model score from confidence',()=>{
 render(<TripSummary route={{points:Array(27).fill(pt),summary:{warningStatus:'CACHED',canShowAllClear:false}}} layer="risk"/>);
 expect(screen.getByText('Low')).toBeTruthy();
 expect(screen.getByText(/Limited confidence/)).toBeTruthy();
 expect(screen.queryByText(/27 of 27/)).toBeNull();
 expect(screen.queryByText('Check conditions')).toBeNull();
});
it('keeps warnings visible above limited forecasts',()=>{
 render(<TripSummary route={{points:[pt],summary:{officialWarningActive:true,officialWarnings:[{headline:'Fog advisory'}]}}} layer="risk"/>);
 expect(screen.getByRole('alert').textContent).toContain('Fog advisory');
});
it('separates uncertain low, high, stale and warning sections',()=>{
 expect(forecastColor('risk',pt)).toBe(riskShade(6.6));
 expect(forecastColor('risk',pt,{...pt,riskScore:65})).toBe(riskShade(65));
 expect(forecastColor('risk',pt,{...pt,dataStatus:'STALE_CACHE'})).toBe(unknown);
 expect(forecastColor('risk',pt,{...pt,warningAtEta:true})).toBe('#7E22CE');
 expect(forecastColor('visibility',pt)).toBe('#1e40af');
});
for(const [text,point,extra] of [
 [/Some sections have no fresh forecast/,{...pt,dataStatus:'UNAVAILABLE'},{}],
 [/Fog is possible/,{...pt,signals:['MIST']},{}],
 [/Forecasts differ/,{...pt,modelCheck:'SPLIT'},{}],
 [/Fog is possible/ ,pt,{forecastAgreement:'MOISTURE_CAUTION'}],
 [/3.28 km/,{...pt,modelCheck:'SAME_BAND',visibilityModel:'IFS'},{canShowAllClear:true}],
 [/^High$/,{...pt,riskScore:59},{}],
 [/^Severe$/,{...pt,riskScore:86},{}],
 [/^Moderate$/,{...pt,riskScore:35},{}]
]) it(String(text),()=>{
 render(<TripSummary route={{points:[point,{...point,dataStatus:'LIVE'}],summary:{warningStatus:'LIVE',...extra}}} layer="risk"/>);
 expect(screen.getByText(text)).toBeTruthy();
});

it('counts actual extra checks separately from visibility',()=>{
 const checked={...pt,modelCheck:'SAME_BAND'};
 expect(single(checked)).toBe(false);
 render(<TripSummary route={{points:[checked,checked],summary:{weatherChecks:1,visibilityChecks:2}}} layer="risk"/>);
 expect(screen.getByText(/Visibility 2\/2 · Extra fog checks 1\/2/)).toBeTruthy();
});
