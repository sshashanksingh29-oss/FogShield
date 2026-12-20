import {afterEach,it,expect,vi} from 'vitest';
import {render,screen,fireEvent} from '@testing-library/react';
import {MemoryRouter} from 'react-router-dom';
import {SavedTrip,snapshot} from '../components/planner/SavedTrip';
import {apiClient} from '../services/apiClient';
const item={id:'a',origin:{label:'Delhi'},destination:{label:'Agra'}};
const route={distanceKm:203.4,durationMinutes:152,points:[
 {dataStatus:'LIVE',riskScore:25,visibilityMeters:2130,distanceKm:101.7,modelCheck:'SINGLE'},
 {dataStatus:'STALE_CACHE',riskScore:99,visibilityMeters:2,distanceKm:135}
]};
const trip=snapshot(route,'2026-12-21T17:30:00Z');
afterEach(()=>vi.restoreAllMocks());
it('shows selected route statistics and an overnight arrival in IST',()=>{
 render(<MemoryRouter><SavedTrip item={{...item,trip}}/></MemoryRouter>);
 for(const value of ['203.4 km','2 h 32 min','2.13 km','101.7 km',/Saved fog risk · Moderate/,/22 Dec.*1:32/i,/Partial coverage/])expect(screen.getByText(value)).toBeTruthy();
});
it('upgrades old bookmarks on request',async()=>{
 const update=vi.fn();
 const check=vi.spyOn(apiClient,'analyzeRoute').mockResolvedValue({routes:[route]});
 render(<MemoryRouter><SavedTrip item={item} onUpdate={update}/></MemoryRouter>);
 expect(check).not.toHaveBeenCalled();
 fireEvent.click(screen.getByText('Get trip details'));
 await vi.waitFor(()=>expect(update).toHaveBeenCalledWith(expect.objectContaining({id:'a',trip:expect.objectContaining({km:203.4,band:1})})));
});
it('preserves saved details when weather data is missing',async()=>{
 const update=vi.fn();
 vi.spyOn(apiClient,'analyzeRoute').mockResolvedValue({routes:[{points:[]}]});
 render(<MemoryRouter><SavedTrip item={{...item,trip:{...trip,departureIso:new Date(Date.now()+86400000).toISOString()}}} onUpdate={update}/></MemoryRouter>);
 fireEvent.click(screen.getByText('Update forecast'));
 await screen.findByRole('alert');
 expect(update).not.toHaveBeenCalled();
 expect(screen.getByText('203.4 km')).toBeTruthy();
});
