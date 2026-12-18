import { useEffect, useState } from 'react';
import { Plus } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useLanguage } from '../context/LanguageContext';
import { apiClient } from '../services/apiClient';
import { ErrorBanner } from '../components/common/ErrorBanner';
import { HazardCard } from '../components/hazards/HazardCard';
import { HazardReportModal } from '../components/hazards/HazardReportModal';

export function HazardsPage() {
  const { t } = useLanguage();
  const { isAuthenticated, loginDemo } = useAuth();
  const [hazards, setHazards] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [modalOpen, setModalOpen] = useState(false);

  const loadHazards = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await apiClient.listHazards();
      setHazards(res.hazards || []);
    } catch (err) {
      setError(err.message || 'Unable to load hazards.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHazards();
  }, []);

  const openReport = () => {
    if (!isAuthenticated) loginDemo();
    setModalOpen(true);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold text-navy-900 dark:text-white">
            {t('hazards.title')}
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
            {t('hazards.subtitle')}
          </p>
        </div>
        <button
          type="button"
          onClick={openReport}
          className="inline-flex items-center gap-2 rounded-xl bg-tealbrand-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-tealbrand-700"
        >
          <Plus className="h-4 w-4" />
          <span>{t('hazards.reportBtn')}</span>
        </button>
      </div>

      <ErrorBanner message={error} onRetry={loadHazards} />

      {loading ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          <div className="h-40 animate-pulse rounded-2xl bg-slate-200 dark:bg-navy-800" />
          <div className="h-40 animate-pulse rounded-2xl bg-slate-200 dark:bg-navy-800" />
        </div>
      ) : hazards.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500 dark:border-navy-700 dark:bg-navy-900 dark:text-slate-400">
          {t('hazards.empty')}
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {hazards.map((hz) => (
            <HazardCard key={hz.hazardId} hazard={hz} />
          ))}
        </div>
      )}

      <HazardReportModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onCreated={(created) => setHazards((prev) => [created, ...prev])}
      />
    </div>
  );
}
