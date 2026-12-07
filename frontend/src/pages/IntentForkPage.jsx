import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../contexts/AuthContext';
import { setUserIntent } from '../services/api';
import { LanguageSwitcher } from '../components/shared/LanguageSwitcher';

const INTENTS = [
  { key: 'farmer', icon: '🌾', titleKey: 'onboarding.intent_farmer', descKey: 'onboarding.intent_farmer_desc', dest: '/app/dashboard' },
  { key: 'builder', icon: '🤖', titleKey: 'onboarding.intent_builder', descKey: 'onboarding.intent_builder_desc', dest: '/studio' },
  { key: 'organization', icon: '🏢', titleKey: 'onboarding.intent_org', descKey: 'onboarding.intent_org_desc', dest: '/app/dashboard' },
];

/**
 * One-time intent fork for accounts without an intent yet.
 * Farmer → Bengali-first home; Builder → AI Studio; Organisation → farmer app
 * (shared KBs/agents live in Studio but the default surface stays simple).
 */
export default function IntentForkPage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const [selected, setSelected] = useState('farmer');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const choose = async () => {
    setBusy(true);
    setError('');
    try {
      await setUserIntent(selected);
      const dest = INTENTS.find((i) => i.key === selected)?.dest || '/app/dashboard';
      // Full reload so AuthContext refetches /me (with intent) before routing guards run.
      window.location.href = dest;
    } catch (err) {
      setError(err.message || 'Something went wrong');
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-bg flex flex-col">
      <header className="flex items-center justify-between px-4 py-3">
        <span className="flex items-center gap-2">
          <span className="text-2xl" aria-hidden="true">🌾</span>
          <span className="text-lg font-bold text-primary-dark">{t('app.name')}</span>
        </span>
        <LanguageSwitcher compact />
      </header>
      <main className="flex-1 flex items-center justify-center px-4 pb-12">
        <div className="w-full max-w-lg animate-fade-up">
          <h1 className="text-2xl font-extrabold text-text-primary text-center">{t('onboarding.intent_title')}</h1>
          <p className="text-center text-sm text-text-secondary mt-2 mb-6">
            {t('onboarding.intent_subtitle')}
            {user?.username ? ` (${user.username})` : ''}
          </p>
          {error && <p role="alert" className="mb-4 rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-sm text-red-700">{error}</p>}
          <div className="space-y-3" role="radiogroup" aria-label={t('onboarding.intent_title')}>
            {INTENTS.map((intent) => {
              const active = selected === intent.key;
              return (
                <button
                  key={intent.key}
                  type="button"
                  role="radio"
                  aria-checked={active}
                  onClick={() => setSelected(intent.key)}
                  className={`w-full flex items-center gap-4 rounded-2xl border-2 p-4 text-left transition ${active ? 'border-primary bg-primary/5 shadow-card' : 'border-border bg-surface hover:border-primary/50'}`}
                >
                  <span className="text-3xl" aria-hidden="true">{intent.icon}</span>
                  <span>
                    <span className="block font-bold text-text-primary">{t(intent.titleKey)}</span>
                    <span className="block text-sm text-text-secondary mt-0.5">{t(intent.descKey)}</span>
                  </span>
                  <span className={`ml-auto w-5 h-5 rounded-full border-2 flex items-center justify-center ${active ? 'border-primary bg-primary text-white text-xs' : 'border-border'}`} aria-hidden="true">{active ? '✓' : ''}</span>
                </button>
              );
            })}
          </div>
          <button
            type="button"
            onClick={choose}
            disabled={busy}
            className="mt-6 w-full rounded-xl bg-primary text-white font-bold py-3.5 disabled:opacity-50"
          >
            {busy ? '…' : t('onboarding.intent_continue')}
          </button>
        </div>
      </main>
    </div>
  );
}
