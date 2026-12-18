const BAND_STYLES = {
  LOW: 'bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800',
  MODERATE: 'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800',
  HIGH: 'bg-orange-50 text-orange-800 border-orange-200 dark:bg-orange-950/60 dark:text-orange-300 dark:border-orange-800',
  SEVERE: 'bg-red-50 text-red-800 border-red-200 dark:bg-red-950/60 dark:text-red-300 dark:border-red-800',
  UNKNOWN: 'bg-slate-100 text-slate-700 border-slate-300 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700',
};

export function RiskBadge({ band = 'UNKNOWN', score = null, size = 'md' }) {
  const style = BAND_STYLES[band] || BAND_STYLES.UNKNOWN;
  const pad = size === 'sm' ? 'px-2 py-0.5 text-xs' : 'px-2.5 py-1 text-xs font-semibold';
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border ${pad} ${style}`}>
      <span className="h-2 w-2 rounded-full bg-current" aria-hidden="true" />
      <span>{band}</span>
      {score !== null && score !== undefined && (
        <span className="tabular-nums font-bold">{score}/100</span>
      )}
    </span>
  );
}
