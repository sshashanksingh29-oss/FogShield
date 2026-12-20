import {it,expect} from 'vitest';
import {render,screen} from '@testing-library/react';
import {TripSummary} from '../components/map/TripSummary';
it('reports the checkpoint and weather evidence for a caution floor',()=>{
 const p={distanceKm:0,visibilityMeters:3280,riskScore:12.4,dataStatus:'CACHED',modelCheck:'SINGLE'};
 const q={...p,distanceKm:10,baseRiskScore:12.4,riskScore:25,etaIso:'2026-12-21T01:45:00Z',etaIst:'07:15 IST',signals:['MET_MOISTURE'],riskAdjustment:'MET_MOISTURE',humidityPct:96,windSpeedKmh:5,dewPointSpreadC:0.6};
 const route={points:[p,q],segments:[{fromIndex:0,toIndex:1,riskScore:25}],summary:{airportFeed:'CHECKED',warningStatus:'LIVE'}};
 render(<TripSummary route={route} layer="risk"/>);
 expect(screen.getByText('Moderate')).toBeTruthy();
 expect(screen.getByText(/12.4 → 25/)).toBeTruthy();
 expect(screen.getByText(/Humidity 96%/)).toBeTruthy();
 expect(screen.getByText(/3.28 km/)).toBeTruthy();
 expect(screen.getByText('10 km')).toBeTruthy();
});
