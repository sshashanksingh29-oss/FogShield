import {choice,options} from './hazardOptions';
import { useState } from 'react';
import { Camera, X } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { apiClient } from '../../services/apiClient';

export function HazardReportModal({ open, onClose, onCreated, initialType="DENSE_FOG", community=false }) {
  const { t, lang } = useLanguage();
  const [hazardType, setHazardType] = useState(initialType);
  const [severity, setSeverity] = useState('HIGH');
  const [lat, setLat] = useState(community?'':'27.825');
  const [lng, setLng] = useState(community?'':'77.675');
  const [description, setDescription] = useState('');
  const [file, setFile] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  if (!open) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      if(!description.trim()) throw new Error('Enter observation details.');
      let imageKey = null;
      if (file) {
        if (file.size > 5 * 1024 * 1024) {
          throw new Error('Image must be 5 MB or smaller.');
        }
        const uploadInfo = await apiClient.getHazardUploadUrl(file.type, file.size);
        await apiClient.uploadHazardFile(uploadInfo.uploadUrl, file);
        imageKey = uploadInfo.imageKey;
      }

      const res = await apiClient.createHazard({
        lat: Number(lat),
        lng: Number(lng),
        hazardType,
        severity,
        description,
        imageKey,
      });
      onCreated(res.hazard);
      setDescription('');
      setFile(null);
      onClose();
    } catch (err) {
      setError(err.message || 'Failed to submit hazard report.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/70 p-4 backdrop-blur-sm">
      <div role="dialog" aria-modal="true" aria-label={t('hazards.reportBtn')} className="max-h-[90dvh] overflow-y-auto w-full max-w-lg rounded-2xl border border-slate-200 bg-white p-6 shadow-xl dark:border-navy-700 dark:bg-navy-900">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-lg font-bold text-navy-900 dark:text-white">
            {t('hazards.reportBtn')}
          </h2>
          <button
            type="button"
            aria-label={t('common.cancel')} disabled={submitting} onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 dark:hover:bg-navy-800"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {community && <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">{lang==='hi'?'स्थान, विवरण और फोटो सार्वजनिक होंगे। निजी जानकारी साझा न करें।':'Your location coordinates, details and photo will be public. Avoid personal information.'}</p>}
        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="hz-type" className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
                {t('hazards.typeLabel')}
              </label>
              <select id="hz-type"
                value={hazardType}
                onChange={(e) => setHazardType(e.target.value)}
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm dark:border-navy-700 dark:bg-navy-800 dark:text-white"
              >
                {options.map(([code,en,hi])=><option key={code} value={code}>{lang==='hi'?hi:en}</option>)}
              </select>
            </div>
            <div>
              <label htmlFor="hz-severity" className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
                {t('hazards.severityLabel')}
              </label>
              <select id="hz-severity"
                value={severity}
                onChange={(e) => setSeverity(e.target.value)}
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm dark:border-navy-700 dark:bg-navy-800 dark:text-white"
              >
                <option value="LOW">{lang==='hi'?'कम':'Low'}</option>
                <option value="MEDIUM">{lang==='hi'?'मध्यम':'Medium'}</option>
                <option value="HIGH">{lang==='hi'?'अधिक':'High'}</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="hz-lat" className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
                {t('hazards.latLabel')}
              </label>
              <input id="hz-lat"
                type="number"
                step="any" min="-90" max="90" placeholder="27.825"
                value={lat}
                onChange={(e) => setLat(e.target.value)}
                required
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm dark:border-navy-700 dark:bg-navy-800 dark:text-white"
              />
            </div>
            <div>
              <label htmlFor="hz-lng" className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
                {t('hazards.lngLabel')}
              </label>
              <input id="hz-lng"
                type="number"
                step="any" min="-180" max="180" placeholder="77.675"
                value={lng}
                onChange={(e) => setLng(e.target.value)}
                required
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm dark:border-navy-700 dark:bg-navy-800 dark:text-white"
              />
            </div>
          </div>

          <div>
            <label htmlFor="hz-desc" className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
              {t('hazards.descLabel')}
            </label>
            <textarea id="hz-desc"
              rows={3} maxLength={250}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              required
              placeholder={lang==='hi'?'अपने शब्दों में लिखें…':'Describe what you saw…'}
              aria-describedby="hazard-example" 
              className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm dark:border-navy-700 dark:bg-navy-800 dark:text-white"
            />
            <p id="hazard-example" className="mt-1 text-xs text-slate-600 dark:text-slate-300">
              {hazardType!=='OTHER' && (lang==='hi'?'उदाहरण — ':'Example — ')}{choice(hazardType)[lang==='hi'?4:3]}
            </p>
          </div>

          <div>
            <label htmlFor="hz-photo" className="mb-1 flex items-center gap-1.5 text-xs font-semibold text-slate-600 dark:text-slate-300">
              <Camera className="h-3.5 w-3.5" />
              {t('hazards.photoLabel')}
            </label>
            <input id="hz-photo"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="block w-full text-xs text-slate-500 file:mr-3 file:rounded-lg file:border-0 file:bg-tealbrand-600/10 file:px-3 file:py-1.5 file:font-semibold file:text-tealbrand-700 dark:text-slate-300 dark:file:text-tealbrand-400"
            />
          </div>

          {error && <p className="text-xs font-medium text-red-600">{error}</p>}

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              disabled={submitting} onClick={onClose}
              className="rounded-xl border border-slate-200 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 dark:border-navy-700 dark:text-slate-300 dark:hover:bg-navy-800"
            >
              {t('common.cancel')}
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-xl bg-tealbrand-600 px-5 py-2 text-sm font-semibold text-white hover:bg-tealbrand-700 disabled:opacity-50"
            >
              {submitting ? '...' : t('hazards.submitReport')}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
