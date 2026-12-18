import {
  Activity,
  AlertTriangle,

  Database,
  Eye,
  Gauge,
  Radio,
  ShieldAlert,
  Users,
} from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { formatIstTime } from '../../utils/istTime';
import { RiskBadge } from '../common/RiskBadge';

const AGREEMENT_STYLES = {
  AGREED: 'bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800',
  CONFLICTING_OFFICIAL_WARNING: 'bg-red-50 text-red-800 border-red-200 dark:bg-red-950/50 dark:text-red-300 dark:border-red-800',
  CONFLICTING_SOURCES: 'bg-orange-50 text-orange-800 border-orange-200 dark:bg-orange-950/50 dark:text-orange-300 dark:border-orange-800',
  MOISTURE_CAUTION: 'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800',
  PARTIAL_DATA: 'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800',
  UNAVAILABLE: 'bg-slate-100 text-slate-700 border-slate-300 dark:bg-navy-800 dark:text-slate-300 dark:border-navy-700',
};

export function FogRiskBreakdown({ route }) {
  const { t } = useLanguage();
  if (!route) return null;
  const s = route.summary || {};
  const warnings = s.officialWarnings || [];
  const sources = s.sourcesUsed || [];
  const agreement = s.forecastAgreement || 'UNAVAILABLE';

  return (
    <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-navy-700 dark:bg-navy-900">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-display text-base font-bold text-navy-900 dark:text-white">
          {t('planner.breakdownHeading')}
        </h2>
        <div className="flex flex-wrap items-center gap-2">
          {s.band==='LOW' && s.canShowAllClear===false ? <span className="font-semibold text-sm">{s.officialWarningActive?'Official warning':'Check conditions'}</span> :
          <RiskBadge band={s.band} score={s.peakRiskScore} />}
          {s.canShowAllClear === false && s.band === 'LOW' && (
            <span className="rounded-full border border-amber-300 bg-amber-50 px-2.5 py-0.5 text-xs font-semibold text-amber-800 dark:border-amber-700 dark:bg-amber-950/60 dark:text-amber-300">
              {s.officialWarningActive ? 'Warning Override' : 'Caution'}
            </span>
          )}
        </div>
      </div>

      {(s.dataStatus === 'UNAVAILABLE' || s.dataStatus === 'OUT_OF_RANGE') && (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-700 dark:bg-amber-950/50 dark:text-amber-200">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{t('planner.unavailableWarning')}</span>
        </div>
      )}

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        <div className="rounded-xl bg-slate-50 p-3 dark:bg-navy-800">
          <p className="flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
            <ShieldAlert className="h-3.5 w-3.5 text-tealbrand-600 dark:text-tealbrand-400" />
            {t('planner.peakRisk')}
          </p>
          <p className="mt-1 tabular-nums text-lg font-bold text-navy-900 dark:text-white">
            {s.peakRiskScore ?? '--'}/100
          </p>
        </div>

        <div className="rounded-xl bg-slate-50 p-3 dark:bg-navy-800">
          <p className="flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
            <Eye className="h-3.5 w-3.5 text-tealbrand-600 dark:text-tealbrand-400" />
            {t('planner.minVisibility')}
          </p>
          <p className="mt-1 tabular-nums text-lg font-bold text-navy-900 dark:text-white">
            {s.minVisibilityMeters !== null && s.minVisibilityMeters !== undefined
              ? `${s.minVisibilityMeters.toLocaleString()} m`
              : 'N/A'}
          </p>
        </div>

        <div className="rounded-xl bg-slate-50 p-3 dark:bg-navy-800">
          <p className="flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
            <Gauge className="h-3.5 w-3.5 text-tealbrand-600 dark:text-tealbrand-400" />
            {t('planner.forecastAgreement')}
          </p>
          <span
            className={`mt-1 inline-block rounded-md border px-2 py-0.5 text-[11px] font-bold ${
              AGREEMENT_STYLES[agreement] || AGREEMENT_STYLES.UNAVAILABLE
            }`}
          >
            {agreement.replace(/_/g, ' ')}
          </span>
        </div>

        <div className="rounded-xl bg-slate-50 p-3 dark:bg-navy-800">
          <p className="flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
            <Users className="h-3.5 w-3.5 text-tealbrand-600 dark:text-tealbrand-400" />
            {t('planner.communityObs')}
          </p>
          <p className="mt-1 tabular-nums text-sm font-bold text-navy-900 dark:text-white">
            {s.communityHazardsCount ?? 0} active
          </p>
        </div>

        <div className="rounded-xl bg-slate-50 p-3 dark:bg-navy-800">
          <p className="flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
            <Activity className="h-3.5 w-3.5 text-tealbrand-600 dark:text-tealbrand-400" />
            {t('planner.dataStatus')}
          </p>
          <p className="mt-1 text-sm font-bold text-navy-900 dark:text-white">
            {s.dataStatus || 'UNAVAILABLE'}
          </p>
        </div>
      </div>

      {/* Official Weather Warning Status */}
      <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 dark:border-navy-700 dark:bg-navy-800/70">
        <p className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-slate-600 dark:text-slate-300">
          <Radio className="h-3.5 w-3.5 text-tealbrand-600 dark:text-tealbrand-400" />
          {t('planner.officialWarningStatus')} ({s.warningStatus || 'UNAVAILABLE'})
        </p>
        {warnings.length > 0 ? (
          <ul className="mt-2 space-y-2">
            {warnings.map((w) => (
              <li
                key={w.warningId}
                className="rounded-lg border border-red-200 bg-red-50/80 p-2.5 text-xs text-red-900 dark:border-red-800/60 dark:bg-red-950/50 dark:text-red-200"
              >
                <div className="font-bold">
                  {w.event} · {w.severity} ({w.source})
                </div>
                <p className="mt-0.5">{w.headline || w.description}</p>
                <p className="mt-1 text-[11px] opacity-80">
                  Area: {w.areaDesc || 'Corridor region'} · Valid until {formatIstTime(w.expiresIso)}
                </p>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-1.5 text-xs text-slate-600 dark:text-slate-300">
            {t(['LIVE','CACHED'].includes(s.warningStatus) ? 'planner.noActiveWarning' : 'planner.unverified')}
          </p>
        )}
      </div>

      {/* Contributing Factors */}
      <ul className="space-y-1.5 text-sm text-slate-700 dark:text-slate-300">
        {(s.factors || []).map((factor, i) => (
          <li key={i} className="flex items-start gap-2">
            <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-tealbrand-600 dark:bg-tealbrand-400" />
            <span>{factor}</span>
          </li>
        ))}
      </ul>

      {/* Sources & Retrieval Metadata */}
      {sources.length > 0 && (
        <div className="border-t border-slate-100 pt-3 text-[11px] text-slate-500 dark:border-navy-700/70 dark:text-slate-400">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
            <span className="inline-flex items-center gap-1 font-semibold text-slate-600 dark:text-slate-300">
              <Database className="h-3 w-3" />
              {t('planner.sourcesHeading')}:
            </span>
            {sources.map((src) => (
              <span key={src.name}>
                {src.name} (<strong>{src.status}</strong>)
              </span>
            ))}
            {s.lastUpdatedIso && (
              <span>
                {t('planner.retrievedAt')}: {formatIstTime(s.lastUpdatedIso)}
              </span>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
