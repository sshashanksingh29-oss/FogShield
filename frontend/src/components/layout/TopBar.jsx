import { Link } from 'react-router-dom';
import { Languages, LogIn, LogOut, Menu, Moon, Sun, User } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useLanguage } from '../../context/LanguageContext';
import { useTheme } from '../../context/ThemeContext';

export function TopBar({ onMenuClick }) {
  const { theme, toggleTheme } = useTheme();
  const { lang, toggleLang, t } = useLanguage();
  const { user, isAuthenticated, logout } = useAuth();

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200 bg-white/95 px-4 backdrop-blur dark:border-navy-700 dark:bg-navy-900/95 lg:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onMenuClick}
          className="rounded-lg border border-slate-200 p-2 text-slate-700 hover:bg-slate-100 dark:border-navy-700 dark:text-slate-200 dark:hover:bg-navy-800 lg:hidden"
          aria-label="Open navigation menu"
        >
          <Menu className="h-5 w-5" />
        </button>
        <span className="hidden rounded-full border border-tealbrand-600/30 bg-tealbrand-500/10 px-2.5 py-0.5 text-xs font-medium text-tealbrand-700 dark:text-tealbrand-400 sm:inline-flex">
          {t('common.mockBadge')}
        </span>
      </div>

      <div className="flex items-center gap-2 sm:gap-3">
        <button
          type="button"
          onClick={toggleLang}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 dark:border-navy-700 dark:text-slate-200 dark:hover:bg-navy-800"
          aria-label={t('common.language')}
        >
          <Languages className="h-4 w-4 text-tealbrand-600 dark:text-tealbrand-400" />
          <span>{lang === 'en' ? 'EN / हिं' : 'हिं / EN'}</span>
        </button>

        <button
          type="button"
          onClick={toggleTheme}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 dark:border-navy-700 dark:text-slate-200 dark:hover:bg-navy-800"
          aria-label="Toggle color theme"
        >
          {theme === 'dark' ? (
            <>
              <Sun className="h-4 w-4 text-amber-400" />
              <span className="hidden sm:inline">{t('common.themeLight')}</span>
            </>
          ) : (
            <>
              <Moon className="h-4 w-4 text-navy-700" />
              <span className="hidden sm:inline">{t('common.themeDark')}</span>
            </>
          )}
        </button>

        {isAuthenticated ? (
          <div className="flex items-center gap-2">
            <span className="hidden items-center gap-1.5 rounded-lg bg-slate-100 px-2.5 py-1.5 text-xs font-medium text-slate-700 dark:bg-navy-800 dark:text-slate-200 md:inline-flex">
              <User className="h-3.5 w-3.5 text-tealbrand-600 dark:text-tealbrand-400" />
              {user.name || user.email}
            </span>
            <button
              type="button"
              onClick={logout}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-navy-700 dark:text-slate-200 dark:hover:bg-navy-800"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">{t('nav.signOut')}</span>
            </button>
          </div>
        ) : (
          <Link
            to="/auth"
            className="inline-flex items-center gap-1.5 rounded-lg bg-navy-900 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-navy-800 dark:bg-tealbrand-600 dark:hover:bg-tealbrand-500"
          >
            <LogIn className="h-3.5 w-3.5" />
            <span>{t('nav.signIn')}</span>
          </Link>
        )}
      </div>
    </header>
  );
}
