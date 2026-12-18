import { getStoredUser } from './authService';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api').replace(/\/$/, '');

async function request(path, options = {}) {
  const user = getStoredUser();
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  };

  if (user) {
    if (user.isDemo) {
      headers['X-Demo-User-Id'] = user.userId;
      headers['X-Demo-User-Email'] = user.email;
    } else if (user.token) {
      headers['Authorization'] = `Bearer ${user.token}`;
    }
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  const text = await res.text();
  let data = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { error: text };
  }

  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

export const apiClient = {
  apiBase: API_BASE,
  health: () => request('/health'),
  searchLocations: (q) => request(`/locations/search?q=${encodeURIComponent(q)}`),
  analyzeRoute: (payload) =>
    request('/routes/analyze', { method: 'POST', body: JSON.stringify(payload) }),
  listJourneys: () => request('/journeys'),
  createJourney: (payload) =>
    request('/journeys', { method: 'POST', body: JSON.stringify(payload) }),
  updateJourney: (id, payload) =>
    request(`/journeys/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deleteJourney: (id) =>
    request(`/journeys/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  listHazards: () => request('/hazards'),
  getHazardUploadUrl: (contentType, sizeBytes) =>
    request('/hazards/upload-url', {
      method: 'POST',
      body: JSON.stringify({ contentType, sizeBytes }),
    }),
  createHazard: (payload) =>
    request('/hazards', { method: 'POST', body: JSON.stringify(payload) }),
  getPreferences: () => request('/preferences'),
  updatePreferences: (payload) =>
    request('/preferences', { method: 'PUT', body: JSON.stringify(payload) }),
  runLocalAlertCheck: () => request('/dev/run-alerts', { method: 'POST' }),
  uploadHazardFile: async (uploadUrl, file) => {
    const targetUrl = uploadUrl.startsWith('http')
      ? uploadUrl
      : `${API_BASE.replace(/\/api$/, '')}${uploadUrl}`;
    const res = await fetch(targetUrl, {
      method: 'PUT',
      headers: { 'Content-Type': file.type },
      body: file,
    });
    if (!res.ok) throw new Error('Image upload failed.');
  },
};
