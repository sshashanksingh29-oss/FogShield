import {choice} from './hazardOptions';
import {useLanguage} from '../../context/LanguageContext';
import { AlertTriangle, Clock, MapPin } from 'lucide-react';
import { apiClient } from '../../services/apiClient';

const SEV_STYLES = {
  HIGH: 'bg-red-50 text-red-700 border-red-200 dark:bg-red-950/60 dark:text-red-300 dark:border-red-800',
  MEDIUM: 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800',
  LOW: 'bg-slate-100 text-slate-700 border-slate-200 dark:bg-navy-800 dark:text-slate-300 dark:border-navy-700',
};

export function HazardCard({ hazard }) {
  const {lang}=useLanguage();
  const imageSrc = hazard.imageUrl
    ? hazard.imageUrl.startsWith('http')
      ? hazard.imageUrl
      : `${apiClient.apiBase.replace(/\/api$/, '')}${hazard.imageUrl}`
    : null;

  return (
    <article className="min-w-0 break-words flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-4 shadow-sm dark:border-navy-700 dark:bg-navy-900">
      <div>
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-amber-600 dark:text-amber-400" />
            <h3 className="text-sm font-bold text-navy-900 dark:text-white">
              {choice(hazard.hazardType)?.[lang==='hi'?2:1] || hazard.hazardType.replace(/_/g, ' ')}
            </h3>
          </div>
          <span
            className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${
              SEV_STYLES[hazard.severity] || SEV_STYLES.LOW
            }`}
          >
            {hazard.severity}
          </span>
        </div>

        <p className="mt-2 text-sm text-slate-700 dark:text-slate-300">
          {hazard.description}
        </p>

        {imageSrc && (
          <img
            loading="lazy" src={imageSrc}
            alt={hazard.hazardType}
            className="mt-3 h-36 w-full rounded-xl object-cover"
          />
        )}
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-xs text-slate-500 dark:border-navy-700/70 dark:text-slate-400">
        <span className="inline-flex items-center gap-1 tabular-nums">
          <MapPin className="h-3.5 w-3.5" />
          {Number(hazard.lat).toFixed(3)}, {Number(hazard.lng).toFixed(3)}
        </span>
        <span className="inline-flex items-center gap-1">
          <Clock className="h-3.5 w-3.5" />
          {new Date(hazard.createdAt).toLocaleTimeString([], {
            timeZone:'Asia/Kolkata', hour: '2-digit',
            minute: '2-digit',
          })} IST
        </span>
      </div>
    </article>
  );
}
