import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useLanguage } from '../../context/LanguageContext';
import { formatIstTime } from '../../utils/istTime';

export function computeDynamicMaxDomain(values) {
  const valid = values.filter((v) => v !== null && v !== undefined && !Number.isNaN(v));
  if (!valid.length) return 2000;
  const maxVis = Math.max(...valid);
  const padded = Math.max(1200, maxVis * 1.15);
  return Math.ceil(padded / 500) * 500;
}

export function VisibilityChart({ points = [] }) {
  const { t } = useLanguage();
  if (!points.length) return null;

  const data = points.map((p) => ({
    km: p.distanceKm,
    eta: formatIstTime(p.etaIso),
    visibility:
      p.visibilityMeters !== null && p.visibilityMeters !== undefined
        ? Math.round(p.visibilityMeters)
        : null,
    risk: p.riskScore ?? 0,
    humidity: p.humidityPct,
    spread: p.dewPointSpreadC,
  }));

  const maxDomain = computeDynamicMaxDomain(data.map((d) => d.visibility));

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-navy-700 dark:bg-navy-900">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-display text-base font-bold text-navy-900 dark:text-white">
          {t('planner.chartHeading')}
        </h2>
        <span className="tabular-nums text-xs text-slate-500 dark:text-slate-400">
          Scale: 0 – {maxDomain.toLocaleString()} m
        </span>
      </div>

      <div className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 10, right: 16, left: 4, bottom: 0 }}>
            <defs>
              <linearGradient id="visGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#0D9488" stopOpacity={0.35} />
                <stop offset="95%" stopColor="#0D9488" stopOpacity={0.02} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#94A3B8" opacity={0.25} />
            <XAxis type="number" dataKey="km" unit=" km" domain={[0, "dataMax"]} ticks={data.map(d => d.km)} interval="preserveStartEnd" tick={{ fontSize: 11 }} stroke="#64748B" />
            <YAxis
              domain={[0, maxDomain]}
              tick={{ fontSize: 11 }}
              stroke="#64748B"
              unit="m"
            />
            <Tooltip
              formatter={(value) => [`${Number(value).toLocaleString()} m`, 'Visibility']}
              labelFormatter={(label, payload) => {
                const row = payload?.[0]?.payload;
                if (!row) return label;
                const extra =
                  row.humidity !== null && row.humidity !== undefined
                    ? ` · RH ${Math.round(row.humidity)}% · ΔT ${row.spread ?? '--'}°C`
                    : '';
                return `${label} km (${row.eta}${extra})`;
              }}
            />
            {maxDomain >= 200 && (
              <ReferenceLine y={200} stroke="#DC2626" strokeDasharray="4 4" />
            )}
            {maxDomain >= 500 && (
              <ReferenceLine y={500} stroke="#EA580C" strokeDasharray="4 4" />
            )}
            {maxDomain >= 1200 && (
              <ReferenceLine y={1000} stroke="#D97706" strokeDasharray="4 4" />
            )}
            <Area
              type="linear"
              dataKey="visibility"
              stroke="#0D9488"
              strokeWidth={2.5}
              fill="url(#visGradient)"
              connectNulls={false}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </section>
  );
}
