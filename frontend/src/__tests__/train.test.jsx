import {fireEvent,render,screen} from '@testing-library/react';
import {it,expect,vi} from 'vitest';
import {TrainPlanner} from '../components/planner/TrainPlanner';
import {apiClient} from '../services/apiClient';
vi.mock('../components/map/RouteMap',()=>({RouteMap:()=>null}));
vi.mock('../components/planner/VisibilityChart',()=>({VisibilityChart:()=>null}));
vi.mock('../components/planner/FogRiskBreakdown',()=>({FogRiskBreakdown:()=>null}));
it('compares trains and clears the forecast on direction change',async()=>{
 const route = id=>({name:id+' Shatabdi',routeId:id,summary:{dataStatus:'LIVE'},durationMinutes:320,
 stations:[{code:'CNB',index:0,name:'Kanpur Central',departure:'06:00'},{code:'NDLS',index:1,name:'New Delhi',arrival:'11:20'}],
 points:[0,1].map(index=>({index,visibilityMeters:4200,riskScore:10,etaIst:'2026-12-18 06:00 IST'}))});
 const spy=vi.spyOn(apiClient,'analyzeRoute').mockResolvedValue({routes:[route('12033'),route('12003')]});
 render(<TrainPlanner lang="en"/>);
 fireEvent.click(screen.getByText('Compare trains'));
 expect(await screen.findByText('Kanpur Central · CNB')).toBeInTheDocument();
 expect(spy).toHaveBeenCalledWith(expect.objectContaining({mode:'train',from:'CNB'}));
 fireEvent.click(screen.getByText('12003 Shatabdi'));
 expect(screen.getByText(/12003 Shatabdi · Station/)).toBeInTheDocument();
 fireEvent.click(screen.getByLabelText('Reverse direction'));
 expect(screen.queryByText('Kanpur Central · CNB')).toBeNull();
 spy.mockRestore();
});
