export function LoadingSkeleton({ label }) {
  return (
    <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-navy-700 dark:bg-navy-900">
      <div className="flex items-center gap-3">
        <div className="h-5 w-5 animate-spin rounded-full border-2 border-tealbrand-600 border-t-transparent dark:border-tealbrand-400" />
        <p className="text-sm font-medium text-slate-700 dark:text-slate-200">{label}</p>
      </div>
      <div className="grid gap-3 md:grid-cols-3">
        <div className="h-24 animate-pulse rounded-xl bg-slate-100 dark:bg-navy-800" />
        <div className="h-24 animate-pulse rounded-xl bg-slate-100 dark:bg-navy-800" />
        <div className="h-24 animate-pulse rounded-xl bg-slate-100 dark:bg-navy-800" />
      </div>
      <div className="h-64 animate-pulse rounded-xl bg-slate-100 dark:bg-navy-800" />
    </div>
  );
}
