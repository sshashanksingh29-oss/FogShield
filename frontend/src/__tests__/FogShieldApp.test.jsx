import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { LanguageProvider } from '../context/LanguageContext';
import { ThemeProvider } from '../context/ThemeContext';
import { AuthProvider } from '../context/AuthContext';
import { RiskBadge } from '../components/common/RiskBadge';
import { SafetyDisclaimer } from '../components/common/SafetyDisclaimer';
import { TopBar } from '../components/layout/TopBar';
import { JourneySearchForm } from '../components/planner/JourneySearchForm';
import { cognitoSignIn, isLocalAuthMode } from '../services/authService';

describe('FogShield UI Components', () => {
  beforeEach(() => {
    window.localStorage.clear();
  });
  it('renders RiskBadge with band and score', () => {
    render(<RiskBadge band="SEVERE" score={84} />);
    expect(screen.getByText('SEVERE')).toBeInTheDocument();
    expect(screen.getByText('84/100')).toBeInTheDocument();
  });

  it('renders mandatory SafetyDisclaimer stating index is not accident probability', () => {
    render(
      <LanguageProvider>
        <SafetyDisclaimer />
      </LanguageProvider>
    );
    expect(
      screen.getByText(/does not predict accident probability or guarantee safe road conditions/i)
    ).toBeInTheDocument();
  });

  it('toggles language EN <-> HI and theme Light <-> Dark in TopBar', () => {
    localStorage.clear();
    render(
      <MemoryRouter>
        <ThemeProvider>
          <LanguageProvider>
            <AuthProvider>
              <TopBar onMenuClick={() => {}} />
            </AuthProvider>
          </LanguageProvider>
        </ThemeProvider>
      </MemoryRouter>
    );

    const langBtn = screen.getByRole('button', { name: /language/i });
    expect(langBtn).toHaveTextContent('EN / हिं');
    fireEvent.click(langBtn);
    expect(langBtn).toHaveTextContent('हिं / EN');

    const themeBtn = screen.getByRole('button', { name: /toggle color theme/i });
    fireEvent.click(themeBtn);
    expect(document.documentElement.classList.contains('dark')).toBe(true);
  });

  it('calls swap and submit handlers in JourneySearchForm', () => {
    const onSwap = vi.fn();
    const onSubmit = vi.fn();
    render(
      <LanguageProvider>
        <JourneySearchForm
          origin={{ label: 'New Delhi, Delhi', lat: 28.6139, lng: 77.209 }}
          destination={{ label: 'Agra, Uttar Pradesh', lat: 27.1767, lng: 78.0081 }}
          departureLocal="2026-12-18T06:00"
          includeAlternatives
          loading={false}
          onChangeOrigin={() => {}}
          onChangeDestination={() => {}}
          onChangeDeparture={() => {}}
          onToggleAlternatives={() => {}}
          onSwap={onSwap}
          onSubmit={onSubmit}
        />
      </LanguageProvider>
    );

    fireEvent.click(screen.getByRole('button', { name: /swap origin and destination/i }));
    expect(onSwap).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole('button', { name: /analyze fog risk/i }));
    expect(onSubmit).toHaveBeenCalledTimes(1);
  });

  it('uses local demo auth without AWS Cognito credentials', async () => {
    expect(isLocalAuthMode()).toBe(true);
    const user = await cognitoSignIn('student@fogshield.local', 'unused-pass');
    expect(user.isDemo).toBe(true);
    expect(user.userId).toBe('demo-user-1');
  });
});
