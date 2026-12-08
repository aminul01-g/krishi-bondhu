import { describe, expect, it } from 'vitest';
import en from './en.json';
import bn from './bn.json';

// Regression guard for B-05 (found in live local testing): the dashboard
// header rendered the literal key "nav.dashboard" because the nav block
// lacked a dashboard entry in both locales. Every key the TopBar titleMap
// (Navigation.jsx) can resolve must exist in en AND bn.
const TITLE_MAP_KEYS = [
  'nav.dashboard', 'chat.title', 'market.title', 'diary.title',
  'tips.title', 'emergency.title', 'nav.soil', 'nav.water',
  'nav.field', 'nav.profile', 'app.name',
];

function resolve(obj, dotted) {
  return dotted.split('.').reduce((acc, k) => (acc && typeof acc === 'object' ? acc[k] : undefined), obj);
}

describe('i18n nav/title keys', () => {
  it.each(TITLE_MAP_KEYS)('%s resolves in en and bn', (key) => {
    expect(resolve(en, key), `en ${key}`).toBeTruthy();
    expect(resolve(bn, key), `bn ${key}`).toBeTruthy();
    // and must not echo the raw key itself
    expect(resolve(en, key)).not.toBe(key);
    expect(resolve(bn, key)).not.toBe(key);
  });
});
