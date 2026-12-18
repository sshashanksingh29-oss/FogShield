import {useState} from 'react';
import {fireEvent, render,screen} from '@testing-library/react';
import {it,expect,vi} from 'vitest';
import {LanguageProvider} from '../context/LanguageContext';
import {JourneySearchForm} from '../components/planner/JourneySearchForm';
import {apiClient} from '../services/apiClient';

it('invalidates the previous destination until a different city is selected',async()=>{
 const k={label:'Kanpur',lat:26.4499,lng:80.3319},v={placeId:'v',label:'Varanasi, Uttar Pradesh',lat:25.3176,lng:82.9739};
 const spy=vi.spyOn(apiClient,'searchLocations').mockResolvedValue({places:[v]});
 const submit=vi.fn();
 function TestForm(){
  const [dest,setDest]=useState(k);
  return <JourneySearchForm origin={k} destination={dest} departureLocal="2026-12-18T07:00" onChangeDestination={setDest} onSubmit={()=>submit(dest)}/>;
 }
 render(<LanguageProvider><TestForm/></LanguageProvider>);
 const btn=screen.getByRole('button',{name:/analyze fog risk/i});
 expect(btn).toBeDisabled();
 fireEvent.change(screen.getAllByRole('textbox')[1],{target:{value:'Varanasi'}});
 expect(btn).toBeDisabled();
 fireEvent.click(await screen.findByText(v.label));
 fireEvent.click(btn);
 expect(submit).toHaveBeenCalledWith(v);
 spy.mockRestore();
});
