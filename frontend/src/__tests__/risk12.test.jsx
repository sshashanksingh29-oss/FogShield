import {it,expect} from 'vitest';
import {render,screen} from '@testing-library/react';
import {TripSummary} from '../components/map/TripSummary';
it('keeps adjusted risk without showing the calculation',()=>{
 const p={distanceKm:0,visibilityMeters:3280,riskScore:12.4,dataStatus:'CACHED',modelCheck:'SINGLE'};
 const q={...p,distanceKm:10,baseRiskScore:12.4,riskScore:25,etaIso:'2026-12-21T01:45:00Z',etaIst:'07:15 IST',signals:['MET_MOISTURE'],riskAdjustment:'MET_MOISTURE',humidityPct:96,windSpeedKmh:5,dewPointSpreadC:0.6};
 const route={points:[p,q],segments:[{fromIndex:0,toIndex:1,riskScore:25}],summary:{airportFeed:'CHECKED',warningStatus:'LIVE'}};
 render(<TripSummary route={route} layer="risk"/>);
 expect(screen.getByText('Moderate')).toBeTruthy();
 expect(screen.queryByText(/12.4 → 25|MET Norway|Why the score changed/)).toBeNull();
 expect(screen.queryByText(/Humidity 96%/)).toBeNull();
 expect(screen.getByText(/3.28 km/)).toBeTruthy();
 expect(screen.getByText('10 km')).toBeTruthy();
});
import {FiveDays} from '../components/planner/FiveDays';
import {fireEvent} from '@testing-library/react';
it('offers five dates and lets the user choose the fifth',()=>{
 const days=Array.from({length:5},(_,i)=>({date:'2026-12-2'+(i+1),outlook:'POSSIBLE'}));
 let selected;
 render(<FiveDays days={days} date={days[0].date} onPick={d=>selected=d.date}/>);
 const buttons=screen.getAllByRole('button');
 expect(buttons.length).toBe(5);
 fireEvent.click(buttons[4]);
 expect(selected).toBe('2026-12-25');
});
it('shows an outlook without inventing visibility',()=>{
 render(<TripSummary route={{points:[],summary:{outlook:'POSSIBLE'}}} layer="risk"/>);
 expect(screen.getByText('Fog possible')).toBeTruthy();
 expect(screen.queryByText(/km|MET Norway|Weather checks/)).toBeNull();
});
