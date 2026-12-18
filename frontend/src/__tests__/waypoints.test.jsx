import {render,screen} from '@testing-library/react';
import {it,expect} from 'vitest';
import {WaypointForecast,pointColor} from '../components/planner/WaypointForecast';

it('keeps local colours when route-wide caution applies and shows differing values',()=>{
 const points=[4600,4900,null].map((visibilityMeters,index)=>({
  index,visibilityMeters,lat:26,lng:75,distanceKm:index*8,etaIst:'2026-12-18 05:00 IST',
  riskScore:10,color:'#059669',band:'LOW',dataQuality:'EXACT'}));
 render(<WaypointForecast route={{points,summary:{canShowAllClear:false}}} lang="en"/>);
 expect(screen.getByText(/4,600 – 4,900 m/)).toBeInTheDocument();
 expect(pointColor(points[0])).toMatch(/^#[a-f0-9]{6}$/);
 expect(pointColor(points[2])).toBe('#64748B');
});
