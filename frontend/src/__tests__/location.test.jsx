import {it,expect,vi,afterEach} from 'vitest';
import {render,screen,fireEvent,act} from '@testing-library/react';
import {LanguageProvider} from '../context/LanguageContext';
import {HazardReportModal} from '../components/hazards/HazardReportModal';
import {apiClient} from '../services/apiClient';
const original=Object.getOwnPropertyDescriptor(navigator,'geolocation');
afterEach(()=>{
  if(original) Object.defineProperty(navigator,'geolocation',original);
  else delete navigator.geolocation;
  vi.restoreAllMocks();
});
const coords={latitude:27.825123,longitude:77.675012,accuracy:24};
function start(){
  const getCurrentPosition=vi.fn();
  Object.defineProperty(navigator,'geolocation',{configurable:true,value:{getCurrentPosition}});
  render(<LanguageProvider><HazardReportModal community open onClose={()=>{}} onCreated={()=>{}}/></LanguageProvider>);
  expect(getCurrentPosition).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText('Use my current location'));
  return getCurrentPosition.mock.calls[0];
}
it('only fills the fields and waits for explicit submission',async()=>{
  const send=vi.spyOn(apiClient,'createHazard').mockResolvedValue({hazard:{}});
  const [ok]=start();
  expect(screen.getByText('Submit Report').disabled).toBe(true);
  act(()=>ok({coords}));
  expect(screen.getByLabelText('Latitude').value).toBe('27.825');
  expect(screen.getByLabelText('Longitude').value).toBe('77.675');
  expect(screen.getByText(/±24 m/)).toBeTruthy();
  expect(send).not.toHaveBeenCalled();
  fireEvent.change(screen.getByLabelText('Observation Details'),{target:{value:'Fog near bridge'}});
  await act(async()=>{fireEvent.click(screen.getByText('Submit Report'))});
  expect(send).toHaveBeenCalledWith(expect.objectContaining({lat:27.825,lng:77.675}));
});
it.each([1,2,3])('allows manual input after location error %i',code=>{
  const [,fail]=start();
  act(()=>fail({code}));
  expect(screen.getByText(/enter coordinates below/)).toBeTruthy();
  expect(screen.getByText('Submit Report').disabled).toBe(false);
});
it('keeps manual edits if a late result arrives',()=>{
  const [ok]=start();
  fireEvent.change(screen.getByLabelText('Latitude'),{target:{value:'28'}});
  act(()=>ok({coords}));
  expect(screen.getByLabelText('Latitude').value).toBe('28');
  expect(screen.getByLabelText('Longitude').value).toBe('');
});
