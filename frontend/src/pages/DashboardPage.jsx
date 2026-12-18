import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, BellOff, RefreshCw, Trash2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useLanguage } from '../context/LanguageContext';
import { apiClient } from '../services/apiClient';
import { ErrorBanner } from '../components/common/ErrorBanner';
import { RiskBadge } from '../components/common/RiskBadge';
import { SafetyDisclaimer } from '../components/common/SafetyDisclaimer';

export function DashboardPage({ savedOnly = false }) {
  const { t } = useLanguage();
  const { isAuthenticated, loginDemo } = useAuth();
  const navigate = useNavigate();

  const [journeys, setJourneys] = useState([]);
  const [prefs, setPrefs] = useState({
    riskThreshold: 'HIGH',
    alertsOptIn: false,
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [alertNotice, setAlertNotice] = useState('');

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      if (!isAuthenticated) {
        loginDemo();
      }
      const [jRes, pRes] = await Promise.all([
        apiClient.listJourneys(),
        apiClient.getPreferences(),
      ]);
      setJourneys(jRes.journeys || []);
      if (pRes.preferences) setPrefs(pRes.preferences);
    } catch (err) {
      setError(err.message || 'Failed to load dashboard.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const toggleAlert = async (journey) => {
    const nextEnabled = journey.alertStatus !== 'ACTIVE';
    const res = await apiClient.updateJourney(journey.journeyId, {
      alertsEnabled: nextEnabled,
    });
    setJourneys((prev) =>
      prev.map((j) => (j.journeyId === journey.journeyId ? res.journey : j))
    );
  };

  const removeJourney = async (id) => {
    await apiClient.deleteJourney(id);
    setJourneys((prev) => prev.filter((j) => j.journeyId !== id));
  };

  const updatePrefs = async (patch) => {
    const next = { ...prefs, ...patch };
    setPrefs(next);
    const res = await apiClient.updatePreferences(next);
    if (res.preferences) setPrefs(res.preferences);
  };

  const runLocalAlerts = async () => {
    const res = await apiClient.runLocalAlertCheck();
    setAlertNotice(
      `Checked ${res.checked} monitored journeys; simulated ${res.alertsSent} SNS alert(s).`
    );
  };

  const displayed = savedOnly ? journeys.filter((j) => j.isSavedRoute) : journeys;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-navy-900 dark:text-white">
          {savedOnly ? t('nav.saved') : t('dashboard.title')}
        </h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
          {t('dashboard.subtitle')}
        </p>
      </div>

      <ErrorBanner message={error} onRetry={loadData} />

      {!savedOnly && (
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-navy-700 dark:bg-navy-900">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-display text-base font-bold text-navy-900 dark:text-white">
              {t('dashboard.alertsCard')}
            </h2>
            <button
              type="button"
              onClick={runLocalAlerts}
              className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-navy-700 dark:text-slate-200 dark:hover:bg-navy-800"
            >
              {t('dashboard.runCheck')}
            </button>
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-6">
            <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-700 dark:text-slate-200">
              <input
                type="checkbox"
                checked={Boolean(prefs.alertsOptIn)}
                onChange={(e) => updatePrefs({ alertsOptIn: e.target.checked })}
                className="h-4 w-4 rounded border-slate-300 text-tealbrand-600"
              />
              <span>{t('dashboard.emailAlertsOptIn')}</span>
            </label>

            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
                {t('dashboard.alertThreshold')}:
              </span>
              <select
                value={prefs.riskThreshold || 'HIGH'}
                onChange={(e) => updatePrefs({ riskThreshold: e.target.value })}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold dark:border-navy-700 dark:bg-navy-800 dark:text-white"
              >
                <option value="MODERATE">MODERATE</option>
                <option value="HIGH">HIGH</option>
                <option value="SEVERE">SEVERE</option>
              </select>
            </div>
          </div>

          {alertNotice && (
            <p className="mt-3 text-xs font-medium text-tealbrand-700 dark:text-tealbrand-400">
              {alertNotice}
            </p>
          )}
        </section>
      )}

      <section className="space-y-3">
        <h2 className="font-display text-base font-bold text-navy-900 dark:text-white">
          {t('dashboard.savedRoutes')}
        </h2>

        {loading ? (
          <div className="h-32 animate-pulse rounded-2xl bg-slate-200 dark:bg-navy-800" />
        ) : displayed.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500 dark:border-navy-700 dark:bg-navy-900 dark:text-slate-400">
            {t('dashboard.noJourneys')}
          </div>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {displayed.map((j) => {
              const alertsOn = j.alertStatus === 'ACTIVE';
              return (
                <div
                  key={j.journeyId}
                  className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-4 shadow-sm dark:border-navy-700 dark:bg-navy-900"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="font-semibold text-navy-900 dark:text-white">
                        {j.routeLabel}
                      </p>
                      <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                        {new Date(j.departureIso).toLocaleString()}
                      </p>
                    </div>
                    <RiskBadge band={j.latestRiskBand} score={j.latestRiskScore} size="sm" />
                  </div>

                  <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 dark:border-navy-700/70">
                    <button
                      type="button"
                      onClick={() => toggleAlert(j)}
                      className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-semibold ${
                        alertsOn
                          ? 'bg-tealbrand-600/15 text-tealbrand-700 dark:text-tealbrand-400'
                          : 'bg-slate-100 text-slate-600 dark:bg-navy-800 dark:text-slate-300'
                      }`}
                    >
                      {alertsOn ? <Bell className="h-3.5 w-3.5" /> : <BellOff className="h-3.5 w-3.5" />}
                      {alertsOn ? t('dashboard.alertsEnabled') : t('dashboard.alertsOff')}
                    </button>

                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          navigate('/planner', {
                            state: { preset: { origin: j.origin, destination: j.destination } },
                          })
                        }
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-navy-700 dark:text-slate-200 dark:hover:bg-navy-800"
                      >
                        <RefreshCw className="h-3 w-3" />
                        {t('dashboard.reanalyze')}
                      </button>
                      <button
                        type="button"
                        onClick={() => removeJourney(j.journeyId)}
                        aria-label={t('common.delete')}
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/50"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      <SafetyDisclaimer />
    </div>
  );
}
