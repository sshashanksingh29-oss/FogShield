import {render,screen} from '@testing-library/react';
import {it,expect,vi} from 'vitest';
import {RouteMap} from '../components/map/RouteMap';
import {riskShade,unknown} from '../components/map/forecastLayers';

const sources=vi.hoisted(()=>({}));
vi.mock('../context/LanguageContext',()=>({useLanguage:()=>({lang:'en'})}));
vi.mock('../context/ThemeContext',()=>({useTheme:()=>({theme:'light'})}));
vi.mock('maplibre-gl',()=>({default:{
  Map:class {
    addControl(){} getStyle(){return {};} loaded(){return true;}
    addSource(name,src){sources[name]=src.data;} addLayer(){} fitBounds(){} off(){} remove(){}
  },
  NavigationControl:class {},
  LngLatBounds:class {extend(){} isEmpty(){return false;}},
  Marker:class {setLngLat(){return this;} setPopup(){return this;} addTo(){return this;} remove(){}},
  Popup:class {setHTML(){return this;}}
}}));

it('sends section-specific colours to the default route line even under a route caution',()=>{
 const points=[8,12,30,62,90,null].map((riskScore,i)=>({
   index:i,riskScore,lat:26,lng:80+i/10,visibilityMeters:5000,distanceKm:i*8,
   etaIso:'2026-12-18T01:00:00Z',color:'#059669'}));
 const segments=points.slice(1).map((p,i)=>({fromIndex:i,toIndex:i+1,
   coordinates:[[points[i].lng,26],[p.lng,26]]}));
 render(<RouteMap routes={[{points,segments,routeId:'sample',summary:{canShowAllClear:false}}]}/>);
 expect(screen.queryByRole('button',{name:/formation potential/i})).toBeNull();
 expect(screen.getByRole('button',{name:'Fog risk along route'}).getAttribute('aria-pressed')).toBe('true');
 expect(sources['fogshield-selected-segments'].features.map(f=>f.properties.color))
   .toEqual([riskShade(12),riskShade(30),riskShade(62),riskShade(90),unknown]);
});
