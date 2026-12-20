import {it,expect} from 'vitest';
import {render,screen} from '@testing-library/react';
import {TripSummary} from '../components/map/TripSummary';
import {limitedLow,pointEvidence} from '../components/map/forecastLayers';
it('keeps airport caution separate from route visibility',()=>{
 const pt={distanceKm:0,visibilityMeters:3280,riskScore:12,dataStatus:'LIVE',modelCheck:'SAME_BAND',signals:['AIRPORT_CAUTION'],airport:{station:'VIDP',km:5,caution:true,metres:405,conditional:true}};
 expect(limitedLow(pt)).toBeTruthy();
 expect(pointEvidence(pt)).toContain('airport');
 render(<TripSummary route={{points:[pt],summary:{airportFeed:'CHECKED',canShowAllClear:false,verification:{count:0}}}} layer="risk"/>);
 expect(screen.getByText(/3.28 km/)).toBeTruthy();
 expect(screen.getByText(/Temporary or conditional/)).toBeTruthy();
 expect(screen.queryByText(/Mean absolute error/)).toBeNull();
});
