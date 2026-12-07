import { describe, expect, it } from 'vitest';
import { getSeasonalAdvisory } from './seasonalAdvisory.js';

describe('getSeasonalAdvisory', () => {
  it('maps winter months to Rabi guidance', () => {
    const a = getSeasonalAdvisory(new Date(2026, 0, 15));
    expect(a.seasonEn).toBe('Rabi season');
    expect(a.tipBn.length).toBeGreaterThan(10);
  });

  it('maps monsoon months to Kharif guidance', () => {
    const a = getSeasonalAdvisory(new Date(2026, 7, 15));
    expect(a.seasonEn).toBe('Kharif season');
  });

  it('covers all 12 months with bilingual tips', () => {
    for (let m = 0; m < 12; m += 1) {
      const a = getSeasonalAdvisory(new Date(2026, m, 15));
      expect(a.month).toBe(m + 1);
      expect(a.tipBn).toBeTruthy();
      expect(a.tipEn).toBeTruthy();
    }
  });
});
