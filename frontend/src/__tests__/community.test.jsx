import {it,expect,vi} from 'vitest';
import {render,screen,fireEvent,within} from '@testing-library/react';
import {LanguageProvider} from '../context/LanguageContext';
import {HazardsPage} from '../pages/HazardsPage';
import {apiClient} from '../services/apiClient';
vi.mock('../context/AuthContext',()=>({useAuth:()=>({})}));
it('opens a public report and renders the new card', async()=>{
  vi.spyOn(apiClient,'listHazards').mockResolvedValue({hazards:[]});
  vi.spyOn(apiClient,'createHazard').mockImplementation(async p=>({hazard:{...p,hazardId:'test',createdAt:new Date().toISOString()}}));
  render(<LanguageProvider><HazardsPage community/></LanguageProvider>);
  await screen.findByText('No recent community reports.');
  fireEvent.click(screen.getByRole('button',{name:'Report Road Hazard'}));
  const form=within(screen.getByRole('dialog'));
  for (const [field,value] of [['Latitude','27.825'],['Longitude','77.675'],['Observation Details','Near the bridge']]){
    fireEvent.change(form.getByLabelText(field),{target:{value}});
  }
  fireEvent.click(form.getByText('Submit Report'));
  await screen.findByText('Near the bridge');
  expect(screen.queryByRole('dialog')).toBeNull();
  expect(screen.getByText('HIGH')).toBeTruthy();
  expect(screen.getByText('27.825, 77.675')).toBeTruthy();
});
it('preselects a quick option and keeps examples separate from user input',async()=>{
  vi.spyOn(apiClient,'listHazards').mockResolvedValue({hazards:[]});
  render(<LanguageProvider><HazardsPage community/></LanguageProvider>);
  await screen.findByText('No recent community reports.');
  fireEvent.click(screen.getByText('More hazard types'));
  fireEvent.click(screen.getByText('Animals on the road'));
  const form=within(screen.getByRole('dialog'));
  const select=form.getByLabelText('Hazard Type');
  expect(select.value).toBe('ANIMALS');
  expect(select.options.length).toBe(15);
  expect(form.getByText(/Cattle are crossing/)).toBeTruthy();
  const desc=form.getByLabelText('Observation Details');
  expect(desc.value).toBe('');
  fireEvent.change(desc,{target:{value:'My observation'}});
  fireEvent.change(select,{target:{value:'POTHOLE'}});
  expect(form.getByText(/Deep pothole/)).toBeTruthy();
  expect(desc.value).toBe('My observation');
});
