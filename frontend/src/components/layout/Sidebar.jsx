import { NavLink } from 'react-router-dom';
import {
  AlertOctagon,
  Bookmark,
  CloudFog,
  Compass,
  LayoutDashboard,
  Route,
  X,
} from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';

export function Sidebar({ open, onClose }) {
  const { t } = useLanguage();

  const items = [
    { to: '/', label: t('nav.home'), icon: Compass, end: true },
    { to: '/planner', label: t('nav.planner'), icon: Route },
    { to: '/dashboard', label: t('nav.dashboard'), icon: LayoutDashboard },
    { to: '/saved', label: t('nav.saved'), icon: Bookmark },
    { to: '/hazards', label: t('nav.hazards'), icon: AlertOctagon },
  ];

  const linkClass = ({ isActive }) =>
    `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors ${
      isActive
        ? 'bg-tealbrand-600 text-white shadow-sm'
        : 'text-slate-300 hover:bg-navy-800 hover:text-white'
    }`;

  return (
    <>
      {open && (
        <div
          className="fixed inset-0 z-30 bg-navy-950/60 backdrop-blur-sm lg:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col bg-navy-900 text-white transition-transform duration-200 lg:static lg:translate-x-0 ${
          open ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between border-b border-navy-700/70 px-5 py-4">
          <NavLink to="/" className="flex items-center gap-2.5" onClick={onClose}>
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-tealbrand-600 text-white shadow-sm">
              <CloudFog className="h-5 w-5" />
            </div>
            <div>
              <p className="font-display text-base font-bold leading-tight tracking-tight">
                FogShield
              </p>
              <p className="text-[11px] text-tealbrand-400">{t('tagline')}</p>
            </div>
          </NavLink>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-navy-800 hover:text-white lg:hidden"
            aria-label="Close menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-1.5 px-3 py-5" aria-label="Primary navigation">
          {items.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={onClose}
                className={linkClass}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-navy-700/70 p-4 text-xs text-slate-400">
          <p className="font-semibold text-slate-200">Open-Meteo + AWS SAM</p>
          <p className="mt-1 leading-relaxed">
            Zero-cost winter travel visibility guidance prototype.
          </p>
        </div>
      </aside>
    </>
  );
}
