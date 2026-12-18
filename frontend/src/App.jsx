import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { LanguageProvider } from './context/LanguageContext';
import { ThemeProvider } from './context/ThemeContext';
import { AppShell } from './components/layout/AppShell';
import { AuthPage } from './pages/AuthPage';
import { DashboardPage } from './pages/DashboardPage';
import { HazardsPage } from './pages/HazardsPage';
import { LandingPage } from './pages/LandingPage';
import { PlannerPage } from './pages/PlannerPage';

export default function App() {
  return (
    <ThemeProvider>
      <LanguageProvider>
        <AuthProvider>
          <BrowserRouter>
            <AppShell>
              <Routes>
                <Route path="/" element={<LandingPage />} />
                <Route path="/planner" element={<PlannerPage />} />
                <Route path="/dashboard" element={<DashboardPage />} />
                <Route path="/saved" element={<DashboardPage savedOnly />} />
                <Route path="/hazards" element={<HazardsPage />} />
                <Route path="/auth" element={<AuthPage />} />
              </Routes>
            </AppShell>
          </BrowserRouter>
        </AuthProvider>
      </LanguageProvider>
    </ThemeProvider>
  );
}
