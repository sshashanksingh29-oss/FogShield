/**
 * Deterministic Asia/Kolkata (IST, UTC+05:30) formatting and ISO conversion helpers.
 * Ensures 06:00 AM is consistently interpreted as 06:00 AM IST regardless of browser OS timezone.
 */

const IST_OFFSET_MS = 330 * 60 * 1000;

export function utcIsoToIstInput(utcIso) {
  const ms = new Date(utcIso).getTime();
  if (Number.isNaN(ms)) return '';
  const ist = new Date(ms + IST_OFFSET_MS);
  const pad = (n) => String(n).padStart(2, '0');
  return `${ist.getUTCFullYear()}-${pad(ist.getUTCMonth() + 1)}-${pad(
    ist.getUTCDate()
  )}T${pad(ist.getUTCHours())}:${pad(ist.getUTCMinutes())}`;
}

export function istInputToUtcIso(localStr) {
  if (!localStr || !localStr.includes('T')) {
    return new Date().toISOString();
  }
  // Parse YYYY-MM-DDTHH:mm explicitly with +05:30 offset
  const normalized = localStr.length === 16 ? `${localStr}:00+05:30` : `${localStr}+05:30`;
  const parsed = new Date(normalized);
  if (Number.isNaN(parsed.getTime())) {
    return new Date().toISOString();
  }
  return parsed.toISOString();
}

export function formatIstTime(utcIso) {
  try {
    return new Intl.DateTimeFormat('en-IN', {
      timeZone: 'Asia/Kolkata',
      hour: '2-digit',
      minute: '2-digit',
      hour12: true,
    }).format(new Date(utcIso));
  } catch {
    return utcIso;
  }
}
