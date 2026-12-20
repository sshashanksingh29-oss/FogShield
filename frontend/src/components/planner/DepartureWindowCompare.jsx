import { AlertTriangle, Sparkles } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { formatIstTime } from '../../utils/istTime';
import { RiskBadge } from '../common/RiskBadge';

export function DepartureWindowCompare({
  windows = [],
  recommended = null,
  onPickDepartureIso = null,
}) {
  const { t, lang } = useLanguage();
  if (!windows.length) return null;

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-navy-700 dark:bg-navy-900">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-display text-base font-bold text-navy-900 dark:text-white">
          {t('planner.departureWindowHeading')}
        </h2>
        {recommended && recommended.offsetHours !== 0 && (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300">
            <Sparkles className="h-3.5 w-3.5" />
            {t('planner.recommendedShift')}: {formatIstTime(recommended.departureIso)}
          </span>
        )}
      </div>

      <p className="mt-2 text-xs">{t('planner.compareNote')}</p>
      <div className="mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:grid-cols-7">
        {windows.map((slot) => {
          const isBest =
            recommended && recommended.departureIso === slot.departureIso;
          const timeStr = formatIstTime(slot.departureIso);
          const offsetLabel =
            slot.offsetHours === 0
              ? 'Selected'
              : slot.offsetHours > 0
                ? `+${slot.offsetHours}h`
                : `${slot.offsetHours}h`;

          return (
            <button
              key={slot.departureIso}
              type="button"
              onClick={() => onPickDepartureIso && onPickDepartureIso(slot.departureIso)}
              className={`flex flex-col items-start gap-1.5 rounded-xl border p-3 text-left transition ${
                slot.isSelected
                  ? 'border-navy-900 bg-navy-900/5 dark:border-tealbrand-400 dark:bg-navy-800'
                  : isBest
                    ? 'border-emerald-500 bg-emerald-50/50 dark:border-emerald-600 dark:bg-emerald-950/30'
                    : 'border-slate-200 hover:border-slate-300 dark:border-navy-700 dark:hover:border-navy-600'
              }`}
            >
              <div className="flex w-full items-center justify-between text-[11px] font-semibold text-slate-500 dark:text-slate-400">
                <span>{offsetLabel}</span>
                {slot.officialWarningActive ? (
                  <AlertTriangle className="h-3.5 w-3.5 text-amber-600" title="Official warning active" />
                ) : (
                  isBest && <span className="text-emerald-600 dark:text-emerald-400">{lang === 'hi' ? 'कम स्कोर' : 'Lowest*'}</span>
                )}
              </div>
              <p className="tabular-nums text-sm font-bold text-navy-900 dark:text-white">
                {timeStr}
              </p>
              {slot.officialWarningActive ? <strong className="text-xs text-amber-700">{lang==='hi'?'चेतावनी':'Official warning'}</strong> :
                slot.band==='LOW' && !['LIVE','CACHED'].includes(slot.warningStatus) ?
                <span className="text-xs">{lang==='hi'?'जाँच अधूरी':'Unverified'} · {slot.peakRiskScore}/100</span> :
                <RiskBadge band={slot.band} score={slot.peakRiskScore} size="sm" />}
              <p className="tabular-nums text-[11px] text-slate-500 dark:text-slate-400">
                {slot.metAdjusted && <span className="block">{lang==='hi'?'MET Norway सावधानी':'MET Norway caution'}</span>}
                {slot.modelsConsistent===false && <span className="block text-amber-700 dark:text-amber-300">{lang==="hi"?"मॉडल में अंतर या डेटा अधूरा":"Models differ or incomplete"}</span>}
                Min vis:{' '}
                {slot.minVisibilityMeters !== null && slot.minVisibilityMeters !== undefined
                  ? `${slot.minVisibilityMeters.toLocaleString()} m`
                  : 'N/A'}
              </p>
            </button>
          );
        })}
      </div>
    </section>
  );
}
