import { routeNotice } from '../map/forecastLayers';
import { Clock, Eye, Navigation } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { RiskBadge } from '../common/RiskBadge';

export function RouteComparisonList({ routes = [], selectedRouteId, onSelect }) {
  const { t, lang } = useLanguage();
  if (!routes.length) return null;

  return (
    <div className="space-y-3">
      <h2 className="font-display text-base font-bold text-navy-900 dark:text-white">
        {t('planner.routesHeading')}
      </h2>
      <div className="grid gap-3 md:grid-cols-2">
        {routes.map((route) => {
          const isSelected = route.routeId === selectedRouteId;
          const summary = route.summary || {};
          const showCautionOverride =
            summary.canShowAllClear === false && summary.band === 'LOW';

          return (
            <button
              key={route.routeId}
              type="button"
              onClick={() => onSelect(route.routeId)}
              className={`rounded-2xl border p-4 text-left transition ${
                isSelected
                  ? 'border-tealbrand-600 bg-tealbrand-500/5 ring-2 ring-tealbrand-600/20 dark:border-tealbrand-400 dark:bg-navy-800'
                  : 'border-slate-200 bg-white hover:border-slate-300 dark:border-navy-700 dark:bg-navy-900 dark:hover:border-navy-600'
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="font-semibold text-navy-900 dark:text-white">
                    {route.name}
                  </p>
                  <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                    {route.isMockRoute ? 'Local Corridor Fixture' : route.routeId?.startsWith('osrm-') ? 'OSRM · © OpenStreetMap contributors' : 'Amazon Location Route'}
                  </p>
                </div>
                <div className="flex flex-col items-end gap-1">
                  {!showCautionOverride && <RiskBadge band={summary.band} score={summary.peakRiskScore} size="sm" />}
                  {(summary.officialWarningActive || showCautionOverride) && (
                    <span className="max-w-52 rounded-lg bg-amber-50 px-2 py-1 text-xs font-semibold text-amber-900">
                      {routeNotice(summary,lang==='hi')}
                    </span>
                  )}
                </div>
              </div>

              <div className="mt-3 grid grid-cols-3 gap-2 border-t border-slate-100 pt-3 text-xs dark:border-navy-700/70">
                <div className="flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
                  <Navigation className="h-3.5 w-3.5 text-tealbrand-600 dark:text-tealbrand-400" />
                  <span className="tabular-nums font-semibold">{route.distanceKm} km</span>
                </div>
                <div className="flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
                  <Clock className="h-3.5 w-3.5 text-tealbrand-600 dark:text-tealbrand-400" />
                  <span className="tabular-nums font-semibold">
                    {Math.round(route.durationMinutes)} min
                  </span>
                </div>
                <div className="flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
                  <Eye className="h-3.5 w-3.5 text-tealbrand-600 dark:text-tealbrand-400" />
                  <span className="tabular-nums font-semibold">
                    {summary.minVisibilityMeters !== null &&
                    summary.minVisibilityMeters !== undefined
                      ? `${summary.minVisibilityMeters.toLocaleString()} m`
                      : 'N/A'}
                  </span>
                </div>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
