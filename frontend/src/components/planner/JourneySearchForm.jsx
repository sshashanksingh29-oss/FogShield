import { useEffect, useState } from 'react';
import { ArrowLeftRight, CalendarClock, MapPin, Search } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { apiClient } from '../../services/apiClient';

function PlaceAutocomplete({ label, placeholder, value, onSelect }) {
  const query = value?.label || '';
  const { lang } = useLanguage();
  const [status, setStatus] = useState('idle');
  const [suggestions, setSuggestions] = useState([]);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setStatus('loading');
    setSuggestions([]);
    const timer = setTimeout(async () => {
      try {
        const res = await apiClient.searchLocations(query.trim());
        if (cancelled) return;
        setSuggestions(res.places || []);
        setStatus(res.places?.length ? 'ready' : 'empty');
      } catch {
        if (!cancelled) setStatus('error');
      }
    }, 180);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [query, open]);

  return (
    <div className="relative">
      <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-300">
        {label}
      </label>
      <div className="relative">
        <MapPin className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-tealbrand-600 dark:text-tealbrand-400" />
        <input
          type="text"
          aria-label={label}
          value={query}
          placeholder={placeholder}
          onFocus={() => setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 180)}
          onChange={(e) => {
            setSuggestions([]);
            setStatus('loading');
            onSelect({ label: e.target.value, draft: true });
            setOpen(true);
          }}
          className="w-full rounded-xl border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 focus:border-tealbrand-600 focus:outline-none focus:ring-2 focus:ring-tealbrand-600/20 dark:border-navy-700 dark:bg-navy-800 dark:text-white"
        />
      </div>
      {value?.draft && (
        <p role="status" className="mt-1 text-xs text-amber-800 dark:text-amber-300">
          {status === 'error' ? (lang === 'hi' ? 'खोज विफल। फिर कोशिश करें।' : 'Search failed. Try again.')
            : status === 'empty' ? (lang === 'hi' ? 'यह शहर उपलब्ध नहीं है।' : 'No matching city available.')
            : (lang === 'hi' ? 'सूची से शहर चुनें।' : 'Select a city from the list.')}
        </p>
      )}
      {open && suggestions.length > 0 && (
        <ul className="absolute z-30 mt-1 max-h-52 w-full overflow-auto rounded-xl border border-slate-200 bg-white py-1 shadow-lg dark:border-navy-700 dark:bg-navy-800">
          {suggestions.map((place) => (
            <li key={place.placeId}>
              <button
                type="button"
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => {
                  onSelect(place);

                  setOpen(false);
                }}
                className="flex w-full items-center justify-between px-3 py-2 text-left text-sm hover:bg-slate-100 dark:hover:bg-navy-700"
              >
                <span>{place.label}</span>
                {place.isMockPlace && (
                  <span className="text-[10px] font-medium text-slate-400">Mock</span>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function JourneySearchForm({
  origin,
  destination,
  departureLocal,
  includeAlternatives,
  loading,
  onChangeOrigin,
  onChangeDestination,
  onChangeDeparture,
  onToggleAlternatives,
  onSwap,
  onSubmit,
}) {
  const { t, lang } = useLanguage();
  const selected = [origin, destination].every(p => Number.isFinite(p?.lat) && Number.isFinite(p?.lng));
  const same = selected && origin.lat === destination.lat && origin.lng === destination.lng;
  const blocked = loading || !selected || same;

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (!blocked) onSubmit();
      }}
      className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-navy-700 dark:bg-navy-900"
    >
      <div className="grid gap-3 md:grid-cols-[1fr_auto_1fr] md:items-end">
        <PlaceAutocomplete
          label={t('planner.originLabel')}
          placeholder={t('planner.originPlaceholder')}
          value={origin}
          onSelect={onChangeOrigin}
        />

        <button
          type="button"
          onClick={onSwap}
          title={t('planner.swap')}
          aria-label={t('planner.swap')}
          className="inline-flex h-10 w-10 items-center justify-center self-center rounded-xl border border-slate-200 bg-slate-50 text-slate-700 transition hover:bg-slate-100 dark:border-navy-700 dark:bg-navy-800 dark:text-slate-200 dark:hover:bg-navy-700 md:mb-0.5"
        >
          <ArrowLeftRight className="h-4 w-4" />
        </button>

        <PlaceAutocomplete
          label={t('planner.destinationLabel')}
          placeholder={t('planner.destinationPlaceholder')}
          value={destination}
          onSelect={onChangeDestination}
        />
      </div>

      {same && <p role="alert" className="text-sm text-amber-800 dark:text-amber-300">
        {lang === 'hi' ? 'दो अलग-अलग स्थान चुनें।' : 'Choose two different locations.'}
      </p>}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-[240px] flex-1">
          <label
            htmlFor="departure-input"
            className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-300"
          >
            {t('planner.departureLabel')}
          </label>
          <div className="relative">
            <CalendarClock className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-tealbrand-600 dark:text-tealbrand-400" />
            <input
              id="departure-input"
              type="datetime-local"
              value={departureLocal}
              onChange={(e) => onChangeDeparture(e.target.value)}
              required
              className="w-full rounded-xl border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 focus:border-tealbrand-600 focus:outline-none focus:ring-2 focus:ring-tealbrand-600/20 dark:border-navy-700 dark:bg-navy-800 dark:text-white"
            />
          </div>
        </div>

        <label className="flex cursor-pointer items-center gap-2 pb-2 text-sm text-slate-700 dark:text-slate-200">
          <input
            type="checkbox"
            checked={includeAlternatives}
            onChange={(e) => onToggleAlternatives(e.target.checked)}
            className="h-4 w-4 rounded border-slate-300 text-tealbrand-600 focus:ring-tealbrand-600"
          />
          <span>{t('planner.includeAlts')}</span>
        </label>

        <button
          type="submit"
          disabled={blocked}
          className="inline-flex items-center gap-2 rounded-xl bg-tealbrand-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-tealbrand-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Search className="h-4 w-4" />
          <span>{t('planner.analyzeBtn')}</span>
        </button>
      </div>
    </form>
  );
}
