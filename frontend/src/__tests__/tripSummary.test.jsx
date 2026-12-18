import {expect,it} from 'vitest';
import {render,screen} from '@testing-library/react';
import {TripSummary,tripHighlight} from '../components/map/TripSummary';
const points=[10,25,25,8].map((riskScore,i)=>({riskScore,visibilityMeters:[5010,4700,3200,4000][i],etaIso:'2026-12-19T23:16:00Z',distanceKm:i*8,modelCheck:'SPLIT'}));
const route={points,segments:points.slice(1).map((p,i)=>({riskScore:25,fromIndex:i,toIndex:i+1})),summary:{warningStatus:'LIVE',modelCounts:{SPLIT:4,SAME_BAND:0,SINGLE:0}}};
it('shows the first connected peak, with details closed',()=>{
 const {container}=render(<TripSummary route={route} layer="risk"/>);
 expect(screen.getByText('Moderate')).toBeTruthy();
 expect(screen.getByText('0–24 km')).toBeTruthy();
 expect(container.querySelector('details').open).toBe(false);
});
it('shows the lowest visibility location in Hindi',()=>{
 expect(tripHighlight(route,true,true)).toMatchObject({location:'16 किमी',value:'3.2 किमी'});
});
it('keeps warnings visible when stale',()=>{
 render(<TripSummary route={{...route,points:points.map(p=>({...p,dataStatus:'STALE_CACHE'})),summary:{officialWarningActive:true,officialWarnings:[{headline:'Dense fog'}]}}} layer="risk"/>);
 expect(screen.getByRole('alert').textContent).toContain('Dense fog');
 expect(screen.getByText('No current forecast for this route')).toBeTruthy();
});
