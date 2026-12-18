import { createContext, useContext, useEffect, useState } from 'react';
import en from '../i18n/en.json';
import hi from '../i18n/hi.json';

const DICTIONARIES = { en, hi };
const LanguageContext = createContext(null);

export function LanguageProvider({ children }) {
  const [lang, setLang] = useState(() => {
    try {
      return window.localStorage?.getItem('fogshield_lang') || 'en';
    } catch {
      return 'en';
    }
  });

  useEffect(() => {
    try {
      window.localStorage?.setItem('fogshield_lang', lang);
    } catch {
      // ignore storage errors
    }
    document.documentElement.lang = lang;
  }, [lang]);

  const toggleLang = () => setLang((prev) => (prev === 'en' ? 'hi' : 'en'));

  const t = (keyPath) => {
    const parts = keyPath.split('.');
    let node = DICTIONARIES[lang] || en;
    for (const part of parts) {
      node = node?.[part];
    }
    if (node !== undefined) return node;
    let fallback = en;
    for (const part of parts) {
      fallback = fallback?.[part];
    }
    return fallback ?? keyPath;
  };

  return (
    <LanguageContext.Provider value={{ lang, setLang, toggleLang, t }}>
      {children}
    </LanguageContext.Provider>
  );
}

export function useLanguage() {
  const ctx = useContext(LanguageContext);
  if (!ctx) throw new Error('useLanguage must be used inside LanguageProvider');
  return ctx;
}
