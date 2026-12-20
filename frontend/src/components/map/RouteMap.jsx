import { TripSummary } from './TripSummary';
import { limitedLow, forecastColor, legend, pointEvidence } from './forecastLayers';
import { useEffect, useRef, useState } from 'react';
import maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import { useLanguage } from '../../context/LanguageContext';
import { useTheme } from '../../context/ThemeContext';
import { formatIstTime } from '../../utils/istTime';

const OPEN_RASTER_STYLE = {
  version: 8,
  sources: {
    osm: {
      type: 'raster',
      tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
      tileSize: 256,
      attribution: '&copy; OpenStreetMap contributors',
    },
  },
  layers: [{ id: 'osm', type: 'raster', source: 'osm' }],
};

// An interactive checkpoint diagram for devices without WebGL.
// Use the original coordinates, with no external tile requests.
export function RouteDiagram({route, layer, hi}) {
  const [index, setIndex] = useState(0);
  const pts = (route?.points || []).filter(p=>Number.isFinite(p.lat) && Number.isFinite(p.lng));
  if (!pts.length) return <p>{hi?'मार्ग उपलब्ध नहीं':'No route geometry available'}</p>;
  const lat = pts.map(p=>p.lat), lng = pts.map(p=>p.lng);
  const midY = (Math.max(...lat)+Math.min(...lat))/2;
  const midX = (Math.max(...lng)+Math.min(...lng))/2;
  const cos = Math.cos(midY*Math.PI/180);
  const scale = Math.min(530/Math.max(.001,(Math.max(...lng)-Math.min(...lng))*cos),
    210/Math.max(.001,Math.max(...lat)-Math.min(...lat)));
  const xy = pts.map(p=>[300+(p.lng-midX)*cos*scale,130-(p.lat-midY)*scale]);
  const i = Math.min(index,pts.length-1), point = pts[i];
  const title = hi?'मार्ग का रेखाचित्र · दिशा निर्देश के लिए नहीं':'Route diagram · For forecast viewing only';
  return <section className="p-4 text-sm">
    <p className="font-semibold">{title}</p>
    <svg viewBox="0 0 600 260" className="w-full max-h-80 rounded-xl bg-slate-100" role="img" aria-label={title}>
      {xy.slice(1).map(([x,y],j)=><line key={j} x1={xy[j][0]} y1={xy[j][1]} x2={x} y2={y}
        strokeWidth="6" strokeLinecap="round" stroke={forecastColor(layer,pts[j],pts[j+1])}/>)}
      {xy.map(([x,y],j)=><circle key={j} cx={x} cy={y} r={j===i?8:4}
        stroke={j===i?'#111827':'white'} strokeWidth="2" fill={forecastColor(layer,pts[j])}
        onClick={()=>setIndex(j)} className="cursor-pointer"/>)}
      <circle cx={xy[i][0]} cy={xy[i][1]} r="10" stroke="#111827" fill="none" pointerEvents="none"/>
    </svg>
    <label>{hi?'स्थान चुनें':'Choose checkpoint'} · {i+1}/{pts.length}
      <input className="block w-full accent-teal-600" type="range" min="0" max={pts.length-1}
        value={i} onChange={e=>setIndex(Number(e.target.value))}/>
    </label>
    <p aria-live="polite">{point.distanceKm} km · {point.etaIst} · {point.dataStatus==='STALE_CACHE' || point.visibilityMeters==null ?
      (hi?'ताज़ा दृश्यता उपलब्ध नहीं':'No current visibility') :
      Math.round(point.visibilityMeters)+' m · '+(hi?'जोखिम ':'Risk ')+(point.riskScore??'—')+'/100'} · {pointEvidence(point,hi)}</p>
  </section>;
}

export function RouteMap({
  routes = [],
  selectedRouteId = null,
  hazards = [],
  onSelectRoute = null,
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const markersRef = useRef([]);
  const { lang } = useLanguage();
  const { theme } = useTheme();
  const [layer,setLayer] = useState('risk');
  const current = routes.find(r=>r.routeId===selectedRouteId) || routes[0];
  const hi = lang === 'hi';
  const layerNames = {
    risk: hi ? 'मार्ग पर कोहरे का जोखिम' : 'Fog risk along route',
    visibility: hi ? 'पूर्वानुमानित दृश्यता' : 'Forecast visibility',

  };
  const [mapFailed,setMapFailed] = useState(false);
  const lastRoute = useRef(null);

  useEffect(() => {
    if (!containerRef.current) return undefined;

    let map;
    try {
    map = new maplibregl.Map({
      container: containerRef.current,
      style: OPEN_RASTER_STYLE,
      center: [77.5, 28.1],
      zoom: 6.5,
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
    } catch {
      map?.remove();
      setMapFailed(true);
      return;
    }
    mapRef.current = map;

    return () => {
      markersRef.current.forEach((m) => m.remove());
      markersRef.current = [];
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const listeners = [];
    const renderOverlays = () => {
      const style = map.getStyle();
      if (style?.layers) {
        style.layers
          .filter((l) => l.id.startsWith('fogshield-'))
          .forEach((l) => {
            if (map.getLayer(l.id)) map.removeLayer(l.id);
          });
      }
      if (style?.sources) {
        Object.keys(style.sources)
          .filter((s) => s.startsWith('fogshield-'))
          .forEach((s) => {
            if (map.getSource(s)) map.removeSource(s);
          });
      }

      markersRef.current.forEach((m) => m.remove());
      markersRef.current = [];

      if (!routes.length) return;

      const selectedRoute =
        routes.find((r) => r.routeId === selectedRouteId) || routes[0];
      const areas = (selectedRoute.summary?.officialWarnings || []).flatMap(w => w.areasGeoJson || []);
      if (areas.length) {
        map.addSource('fogshield-areas', {
          type: 'geojson',
          data: { type: 'FeatureCollection', features: areas.map(ring => ({
            type: 'Feature', properties: {}, geometry: {type: 'Polygon', coordinates: [ring]}
          })) }
        });
        map.addLayer({id: 'fogshield-alert-fill', type: 'fill', source: 'fogshield-areas',
          paint: {'fill-color': '#9333EA', 'fill-opacity': 0.14}});
        map.addLayer({id: 'fogshield-alert-border', type: 'line', source: 'fogshield-areas',
          paint: {'line-color': '#7E22CE', 'line-width': 2, 'line-dasharray': [3,2]}});
      }

      routes
        .filter((r) => r.routeId !== selectedRoute.routeId)
        .forEach((alt, idx) => {
          const srcId = `fogshield-alt-${idx}`;
          map.addSource(srcId, {
            type: 'geojson',
            data: {
              type: 'Feature',
              geometry: { type: 'LineString', coordinates: alt.geometry },
            },
          });
          map.addLayer({
            id: `${srcId}-line`,
            type: 'line',
            source: srcId,
            paint: {
              'line-color': theme === 'dark' ? '#94A3B8' : '#475569',
              'line-width': 4,
              'line-opacity': 0.55,
              'line-dasharray': [2, 2],
            },
          });
          if (onSelectRoute) {
            const id = srcId+'-line';
            const select = () => onSelectRoute(alt.routeId);
            map.on('click', id, select);
            listeners.push([id,select]);
          }
        });

      const segmentFeatures = (selectedRoute.segments || []).map((seg) => ({
        type: 'Feature',
        properties: { color: forecastColor(layer, selectedRoute.points[seg.fromIndex], selectedRoute.points[seg.toIndex] || null) },
        geometry: { type: 'LineString', coordinates: seg.coordinates },
      }));

      map.addSource('fogshield-selected-segments', {
        type: 'geojson',
        data: { type: 'FeatureCollection', features: segmentFeatures },
      });

      map.addLayer({
        id: 'fogshield-selected-casing',
        type: 'line',
        source: 'fogshield-selected-segments',
        layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: {
          'line-color': '#0B192C',
          'line-width': 9,
          'line-opacity': 0.35,
        },
      });

      map.addLayer({
        id: 'fogshield-selected-line',
        type: 'line',
        source: 'fogshield-selected-segments',
        layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: {
          'line-color': ['get', 'color'],
          'line-width': layer==='risk' ? 8 : 6,
          'line-opacity': 0.95,
        },
      });

      const bounds = new maplibregl.LngLatBounds();
      selectedRoute.geometry?.forEach(coord => bounds.extend(coord));
      (selectedRoute.points || []).forEach((pt, idx) => {
        bounds.extend([pt.lng, pt.lat]);
        const isEnd = idx === 0 || idx === selectedRoute.points.length - 1;
        const markerColor = forecastColor(layer,pt);
        const el = document.createElement('button');
        el.type = 'button';
        el.className =
          'rounded-full border-2 border-white shadow-md transition-transform hover:scale-125 focus:outline-none';
        el.style.width = isEnd ? '16px' : '11px';
        el.style.height = isEnd ? '16px' : '11px';
        el.style.backgroundColor = markerColor;
        if(layer==='risk' && limitedLow(pt)) el.style.borderStyle='dashed';
        if (pt.modelCheck==='SPLIT') el.style.boxShadow='0 0 0 2px #0f172a';
        if (layer==='risk' && pt.visibilityMeters!=null && Number.isFinite(pt.riskScore)) {
          el.title = (limitedLow(pt)?(hi?'सीमित भरोसा · ':'Limited confidence · '):'') + pt.distanceKm+' km · '+pt.riskScore+'/100 · '+pt.band;
        }
        if (pt.airport?.caution) {
          el.style.outline='3px solid #b45309';
          el.style.outlineOffset=pt.modelCheck==='SPLIT'?'3px':'1px';
          el.title+=' · '+pointEvidence(pt,hi);
        }
        el.setAttribute(
          'aria-label',
          `Waypoint ${idx + 1}: ${limitedLow(pt)?"Limited confidence · ":""} ${pt.band} risk, visibility ${pt.visibilityMeters ?? 'unknown'} meters` + (pt.airport?.caution?' · '+pointEvidence(pt,hi):'')
        );

        const etaLabel = formatIstTime(pt.etaIso);
        const visText =
          pt.visibilityMeters !== null && pt.visibilityMeters !== undefined
            ? `${Math.round(pt.visibilityMeters).toLocaleString()} m`
            : 'Estimated / N/A';

        const popupHtml = `
          <div class="text-xs space-y-1">
            <div class="font-bold text-sm">Km ${pt.distanceKm} · ETA ${etaLabel}</div>
            <div>${hi?'कोहरे का जोखिम':'Fog risk'} · <strong>${pt.band}</strong></div>
            <div>${hi?'दृश्यता':'Visibility'} · <strong>${visText}</strong></div>
            ${pt.dataStatus==='STALE_CACHE'?'<div>Stale forecast</div>':''}
            <div><strong>${pointEvidence(pt,hi)}</strong></div>
          </div>
        `;
        const marker = new maplibregl.Marker({ element: el })
          .setLngLat([pt.lng, pt.lat])
          .setPopup(new maplibregl.Popup({ offset: 14 }).setHTML(popupHtml))
          .addTo(map);
        markersRef.current.push(marker);
      });

      hazards.forEach((hz) => {

        const el = document.createElement('div');
        el.className =
          'flex h-6 w-6 items-center justify-center rounded-full border-2 border-white bg-amber-600 text-[11px] font-bold text-white shadow';
        el.textContent = '!';
        const marker = new maplibregl.Marker({ element: el })
          .setLngLat([hz.lng, hz.lat])
          .setPopup(
            new maplibregl.Popup({ offset: 12 }).setText(
              [hz.hazardType,hz.severity,hz.description].join(' · ')
            )
          )
          .addTo(map);
        markersRef.current.push(marker);
      });

      if (!bounds.isEmpty() && lastRoute.current !== selectedRoute) {
        lastRoute.current = selectedRoute;
        map.fitBounds(bounds, { padding: 48, maxZoom: 11, duration: 500 });
      }
    };

    if (map.loaded() || map.isStyleLoaded() || map.getSource('fogshield-selected-segments')) {
      renderOverlays();
    } else {
      map.once('load', renderOverlays);
    }
    return () => {
      map.off('load', renderOverlays);
      listeners.forEach(([id,handler])=>map.off('click',id,handler));
    };
  }, [lang, layer, routes, selectedRouteId, hazards, theme, onSelectRoute]);

  return (
    <div className="relative overflow-hidden rounded-2xl border border-slate-200 bg-slate-100 shadow-sm dark:border-navy-700 dark:bg-navy-900">
      <div className="border-b border-slate-200 bg-white p-3 dark:border-navy-700 dark:bg-navy-900">
        <div className="flex flex-wrap gap-2">
          {Object.entries(layerNames).map(([key,label]) =>
            <button key={key} type="button" aria-pressed={layer===key} onClick={()=>setLayer(key)}
              className={'rounded-lg px-3 py-2 text-sm font-semibold '+(key===layer?'bg-teal-700 text-white':'bg-slate-100 text-slate-700 dark:bg-navy-800 dark:text-slate-200')}>
              {label}
            </button>)}
        </div>
        <TripSummary route={current} layer={layer} hi={hi}/>
      </div>
      <div className="relative">
      {mapFailed ? <RouteDiagram key={current?.routeId} route={current} hi={hi} layer={layer}/> :
        <div ref={containerRef} className="h-[360px] w-full lg:h-[430px]" />}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 bg-white px-4 py-2.5 text-xs dark:border-navy-700 dark:bg-navy-900">
        <div className="flex flex-wrap items-center gap-3">
          {layer==='risk' && current?.points?.some(limitedLow) &&
            <span className="inline-flex items-center gap-1.5 font-semibold">
              <span className="h-3 w-3 rounded-full border-2 border-dashed border-white bg-teal-700 ring-1 ring-slate-400"/>
              {hi?'कम अंक · सीमित भरोसा':'Low score · Limited confidence'}
            </span>}
          {current?.points?.some(p=>p.airport?.caution) && <span className="inline-flex items-center gap-1.5 font-semibold">
            <span className="h-3 w-3 rounded-full border-2 border-amber-700"/>
            {hi?'पास के हवाई अड्डे पर कम दृश्यता या कोहरा संभव':'Nearby airport fog or visibility caution'}
          </span>}
          {legend(layer,hi).map(([color,label])=>
            <span key={label} className="inline-flex items-center gap-1.5">
              <span className={layer!=='visibility'?'h-3 w-7 rounded-full':'h-3 w-3 rounded-full'} style={{background:color}}/>{layer==='risk'?label.split(' ')[0]:label}
            </span>)}
        </div>
        <span className="text-slate-500 dark:text-slate-400">
          {(routes.find(r => r.routeId === selectedRouteId) || routes[0])?.summary?.officialWarnings?.some(w => w.areasGeoJson?.length) &&
            <strong className="mr-3 text-purple-700 dark:text-purple-300">{lang === 'hi' ? 'बैंगनी क्षेत्र · आधिकारिक चेतावनी' : 'Purple area · Official warning'}</strong>}
          <span className="mr-2 inline-block h-2.5 w-2.5 rounded-full bg-slate-500" />
          {lang === 'hi' ? 'अधूरा डेटा · स्थान पर क्लिक करें' : 'Missing or stale data · Click a point for its forecast'}
        </span>
      </div>
      <details className="px-4 pb-2 text-xs">
        <summary className="cursor-pointer">{hi?'मौसम डेटा स्रोत':'Weather credits'}</summary>
        <a className="underline" href="https://open-meteo.com/">Open-Meteo</a> · <a className="underline" href="https://www.weatherapi.com/">WeatherAPI.com</a> ·
        <a className="underline" href="https://api.met.no/weatherapi/locationforecast/2.0/"> MET Norway</a> (<a className="underline" href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>) · Adapted for route estimates
      </details>
    </div>
  );
}
