import { BrowserRouter } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { LanguageProvider, useLanguage } from './context/LanguageContext';
import { ThemeProvider, useTheme } from './context/ThemeContext';
import { PlannerPage } from './pages/PlannerPage';

function Demo() {
  const { lang, toggleLang } = useLanguage();
  const { theme, toggleTheme } = useTheme();
  const hi = lang === 'hi';
  return <main className="mx-auto max-w-7xl p-4 md:p-8">
    <header className="mb-5 flex flex-wrap items-center gap-4 border-b border-slate-300 pb-4">
      <h1 className="mr-auto text-xl font-bold text-teal-700 dark:text-teal-300">FogShield</h1>
      <button onClick={toggleLang}>EN / हिन्दी</button>
      <button onClick={toggleTheme}>{theme === 'dark' ? (hi?'लाइट':'Light') : (hi?'डार्क':'Dark')}</button>
    </header>
    <p className="mb-5 text-sm">{hi?'सार्वजनिक डेमो · ये अनुमान हैं। यात्रा से पहले आधिकारिक चेतावनी देखें।':'Public demo · Forecasts are estimates. Check official warnings before travel.'}</p>
    <p className="mb-4 text-xs">
      Routing via OSRM and <a className="underline" href="https://routing.openstreetmap.de/about.html">FOSSGIS</a>
      {' · '}<a className="underline" href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>
      {' · '}<a className="underline" href="https://www.openstreetmap.org/fixthemap">Fix the map</a>
    </p>
    <PlannerPage />
  </main>;
}
export default function App() {
  return <ThemeProvider><LanguageProvider><AuthProvider><BrowserRouter>
    <Demo />
  </BrowserRouter></AuthProvider></LanguageProvider></ThemeProvider>;
}
