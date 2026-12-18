import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Shield } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useLanguage } from '../context/LanguageContext';

export function AuthPage() {
  const { t } = useLanguage();
  const { login, loginDemo, register, verifyEmail, isLocalAuth } = useAuth();
  const navigate = useNavigate();

  const [mode, setMode] = useState('login'); // login | register | verify
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [name, setName] = useState('');
  const [code, setCode] = useState('');
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    try {
      if (mode === 'login') {
        await login(email, password);
        navigate('/dashboard');
      } else if (mode === 'register') {
        const res = await register(email, password, name);
        if (res.needsConfirmation) {
          setMode('verify');
        } else {
          navigate('/dashboard');
        }
      } else {
        await verifyEmail(email, code);
        setMode('login');
      }
    } catch (err) {
      setError(err.message || 'Authentication failed.');
    }
  };

  return (
    <div className="mx-auto max-w-md rounded-3xl border border-slate-200 bg-white p-6 shadow-sm dark:border-navy-700 dark:bg-navy-900 sm:p-8">
      <div className="flex items-center gap-2.5 text-tealbrand-600 dark:text-tealbrand-400">
        <Shield className="h-6 w-6" />
        <h1 className="font-display text-xl font-bold text-navy-900 dark:text-white">
          {t('auth.title')}
        </h1>
      </div>
      <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
        {t('auth.subtitle')}
      </p>

      <div className="mt-5 flex gap-2 rounded-xl bg-slate-100 p-1 text-xs font-semibold dark:bg-navy-800">
        <button
          type="button"
          onClick={() => setMode('login')}
          className={`flex-1 rounded-lg py-2 ${
            mode === 'login'
              ? 'bg-white text-navy-900 shadow-sm dark:bg-navy-900 dark:text-white'
              : 'text-slate-500'
          }`}
        >
          {t('auth.loginTab')}
        </button>
        <button
          type="button"
          onClick={() => setMode('register')}
          className={`flex-1 rounded-lg py-2 ${
            mode === 'register'
              ? 'bg-white text-navy-900 shadow-sm dark:bg-navy-900 dark:text-white'
              : 'text-slate-500'
          }`}
        >
          {t('auth.registerTab')}
        </button>
      </div>

      <form onSubmit={handleSubmit} className="mt-5 space-y-4">
        {mode === 'register' && (
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
              {t('auth.name')}
            </label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm dark:border-navy-700 dark:bg-navy-800 dark:text-white"
            />
          </div>
        )}

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
            {t('auth.email')}
          </label>
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm dark:border-navy-700 dark:bg-navy-800 dark:text-white"
          />
        </div>

        {mode !== 'verify' ? (
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
              {t('auth.password')}
            </label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={8}
              className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm dark:border-navy-700 dark:bg-navy-800 dark:text-white"
            />
          </div>
        ) : (
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
              {t('auth.codeLabel')}
            </label>
            <input
              type="text"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              required
              className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm dark:border-navy-700 dark:bg-navy-800 dark:text-white"
            />
          </div>
        )}

        {error && <p className="text-xs font-medium text-red-600">{error}</p>}

        <button
          type="submit"
          className="w-full rounded-xl bg-navy-900 py-2.5 text-sm font-semibold text-white hover:bg-navy-800 dark:bg-tealbrand-600 dark:hover:bg-tealbrand-500"
        >
          {mode === 'login' ? t('auth.submitLogin') : t('auth.submitRegister')}
        </button>
      </form>

      {isLocalAuth && (
        <button
          type="button"
          onClick={() => {
            loginDemo();
            navigate('/dashboard');
          }}
          className="mt-4 w-full rounded-xl border border-tealbrand-600/40 bg-tealbrand-500/10 py-2.5 text-xs font-semibold text-tealbrand-700 hover:bg-tealbrand-500/20 dark:text-tealbrand-400"
        >
          {t('auth.demoLoginBtn')}
        </button>
      )}
    </div>
  );
}
