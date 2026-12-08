import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../contexts/AuthContext';
import { setUserIntent } from '../services/api';
import { LanguageSwitcher } from '../components/shared/LanguageSwitcher';
import { Alert, Button } from '../components/ui';
import { Bot, Check, Sprout, Users } from '../components/ui/Icons.jsx';

const INTENTS = [
  { key: 'farmer', Icon: Sprout, titleKey: 'onboarding.intent_farmer', descKey: 'onboarding.intent_farmer_desc', dest: '/app/dashboard' },
  { key: 'builder', Icon: Bot, titleKey: 'onboarding.intent_builder', descKey: 'onboarding.intent_builder_desc', dest: '/studio' },
  { key: 'organization', Icon: Users, titleKey: 'onboarding.intent_org', descKey: 'onboarding.intent_org_desc', dest: '/app/dashboard' },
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
    <div className="flex min-h-screen flex-col bg-bg">
      <header className="flex items-center justify-between px-4 py-3">
        <span className="flex items-center gap-2">
          <span className="flex h-8 w-8 items-center justify-center rounded-full bg-primary-100 text-primary-dark" aria-hidden="true">
            <Sprout size={18} />
          </span>
          <span className="text-body-lg font-bold text-primary-dark">{t('app.name')}</span>
        </span>
        <LanguageSwitcher compact />
      </header>
      <main className="flex flex-1 items-center justify-center px-4 pb-12">
        <div className="w-full max-w-lg animate-fade-up">
          <h1 className="text-center text-h1 text-text-primary">{t('onboarding.intent_title')}</h1>
          <p className="mb-6 mt-2 text-center text-body text-text-secondary">
            {t('onboarding.intent_subtitle')}
            {user?.username ? ` (${user.username})` : ''}
          </p>
          {error && <Alert tone="danger" className="mb-4">{error}</Alert>}
          <div className="space-y-3" role="radiogroup" aria-label={t('onboarding.intent_title')}>
            {INTENTS.map((intent) => {
              const active = selected === intent.key;
              const Icon = intent.Icon;
              return (
                <button
                  key={intent.key}
                  type="button"
                  role="radio"
                  aria-checked={active}
                  onClick={() => setSelected(intent.key)}
                  className={`flex w-full items-center gap-4 rounded-card border-2 p-4 text-left transition-colors duration-fast ${active ? 'border-primary bg-primary-50 shadow-card' : 'border-border bg-surface hover:border-primary-300'}`}
                >
                  <span className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-full ${active ? 'bg-primary text-white' : 'bg-primary-50 text-primary-dark'}`} aria-hidden="true">
                    <Icon size={24} />
                  </span>
                  <span className="min-w-0">
                    <span className="block font-bold text-text-primary">{t(intent.titleKey)}</span>
                    <span className="mt-0.5 block text-caption text-text-secondary">{t(intent.descKey)}</span>
                  </span>
                  <span
                    className={`ml-auto flex h-5 w-5 shrink-0 items-center justify-center rounded-full border-2 ${active ? 'border-primary bg-primary text-white' : 'border-border'}`}
                    aria-hidden="true"
                  >
                    {active ? <Check size={12} strokeWidth={3} /> : null}
                  </span>
                </button>
              );
            })}
          </div>
          <Button onClick={choose} loading={busy} fullWidth size="lg" className="mt-6">
            {t('onboarding.intent_continue')}
          </Button>
        </div>
      </main>
    </div>
  );
}
