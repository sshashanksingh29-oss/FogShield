import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, CloudFog, Clock, Map, ShieldCheck } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { WINTER_CORRIDOR_PRESETS } from '../services/mockData';
import { SafetyDisclaimer } from '../components/common/SafetyDisclaimer';

export function LandingPage() {
  const { t } = useLanguage();
  const navigate = useNavigate();

  const launchPreset = (preset) => {
    navigate('/planner', { state: { preset } });
  };

  return (
    <div className="space-y-8">
      <section className="relative overflow-hidden rounded-3xl bg-navy-900 px-6 py-10 text-white shadow-lg sm:px-10 sm:py-14">
        <div className="max-w-3xl space-y-5">
          <span className="inline-flex items-center gap-2 rounded-full border border-tealbrand-400/30 bg-tealbrand-500/15 px-3 py-1 text-xs font-semibold text-tealbrand-400">
            <CloudFog className="h-3.5 w-3.5" />
            {t('landing.heroBadge')}
          </span>
          <h1 className="font-display text-3xl font-extrabold leading-tight tracking-tight sm:text-4xl">
            {t('landing.heroTitle')}
          </h1>
          <p className="text-base leading-relaxed text-slate-300">
            {t('landing.heroSubtitle')}
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link
              to="/planner"
              className="inline-flex items-center gap-2 rounded-xl bg-tealbrand-600 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-tealbrand-500"
            >
              <span>{t('landing.ctaPrimary')}</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to="/dashboard"
              className="inline-flex items-center gap-2 rounded-xl border border-slate-600 bg-navy-800 px-5 py-3 text-sm font-semibold text-slate-100 transition hover:bg-navy-700"
            >
              {t('landing.ctaSecondary')}
            </Link>
          </div>
        </div>
      </section>

      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-lg font-bold text-navy-900 dark:text-white">
            {t('landing.presetHeading')}
          </h2>
          <span className="text-xs text-slate-500 dark:text-slate-400">
            Mock corridor geometry + live Open-Meteo visibility
          </span>
        </div>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {WINTER_CORRIDOR_PRESETS.map((preset) => (
            <button
              key={preset.id}
              type="button"
              onClick={() => launchPreset(preset)}
              className="group rounded-2xl border border-slate-200 bg-white p-4 text-left shadow-sm transition hover:border-tealbrand-600 hover:shadow-md dark:border-navy-700 dark:bg-navy-900 dark:hover:border-tealbrand-400"
            >
              <p className="font-display text-sm font-bold text-navy-900 group-hover:text-tealbrand-600 dark:text-white dark:group-hover:text-tealbrand-400">
                {preset.title}
              </p>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                {preset.subtitle}
              </p>
            </button>
          ))}
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="font-display text-lg font-bold text-navy-900 dark:text-white">
          {t('landing.featuresHeading')}
        </h2>
        <div className="grid gap-4 md:grid-cols-3">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-navy-700 dark:bg-navy-900">
            <Map className="h-6 w-6 text-tealbrand-600 dark:text-tealbrand-400" />
            <h3 className="mt-3 font-display text-base font-bold text-navy-900 dark:text-white">
              {t('landing.feature1Title')}
            </h3>
            <p className="mt-1.5 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
              {t('landing.feature1Desc')}
            </p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-navy-700 dark:bg-navy-900">
            <Clock className="h-6 w-6 text-tealbrand-600 dark:text-tealbrand-400" />
            <h3 className="mt-3 font-display text-base font-bold text-navy-900 dark:text-white">
              {t('landing.feature2Title')}
            </h3>
            <p className="mt-1.5 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
              {t('landing.feature2Desc')}
            </p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-navy-700 dark:bg-navy-900">
            <ShieldCheck className="h-6 w-6 text-tealbrand-600 dark:text-tealbrand-400" />
            <h3 className="mt-3 font-display text-base font-bold text-navy-900 dark:text-white">
              {t('landing.feature3Title')}
            </h3>
            <p className="mt-1.5 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
              {t('landing.feature3Desc')}
            </p>
          </div>
        </div>
      </section>

      <SafetyDisclaimer />
    </div>
  );
}
