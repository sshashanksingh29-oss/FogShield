import { Info } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';

export function SafetyDisclaimer({ customText = null }) {
  const { t } = useLanguage();
  return (
    <aside
      role="note"
      aria-label={t('common.disclaimerTitle')}
      className="flex items-start gap-3 rounded-xl border border-tealbrand-600/25 bg-tealbrand-500/5 px-4 py-3 text-xs text-slate-700 dark:border-tealbrand-400/20 dark:bg-navy-800/70 dark:text-slate-300"
    >
      <Info className="mt-0.5 h-4 w-4 shrink-0 text-tealbrand-600 dark:text-tealbrand-400" />
      <div>
        <span className="font-semibold text-navy-900 dark:text-white">
          {t('common.disclaimerTitle')}:{' '}
        </span>
        <span>{customText || t('common.disclaimerBody')}</span>
      </div>
    </aside>
  );
}
