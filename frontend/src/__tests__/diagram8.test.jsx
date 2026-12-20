import {expect,it,vi} from 'vitest';
import {render,screen,fireEvent} from '@testing-library/react';
import {RouteDiagram} from '../components/map/RouteMap';
vi.mock('maplibre-gl',()=>({default:{}}));
it('uses real checkpoints and hides stale scores',()=>{
 const route={points:[{lat:26,lng:80,visibilityMeters:4100,distanceKm:0,riskScore:25,signals:['MIST']},
 {lat:27,lng:79,visibilityMeters:8200,distanceKm:100,riskScore:5,dataStatus:'STALE_CACHE'}]};
 render(<RouteDiagram route={route} layer="risk"/>);
 expect(screen.getByText(/Mist forecast near ETA/)).toBeTruthy();
 fireEvent.change(screen.getByRole('slider'),{target:{value:'1'}});
 expect(screen.getByText(/No current visibility/)).toBeTruthy();
 expect(screen.queryByText(/Risk 5\/100/)).toBeNull();
});
