import { describe, expect, it } from 'vitest';
import { formatTokenUsage } from './ui.jsx';

describe('formatTokenUsage', () => {
  it('formats canonical counters and drops provider-specific extras', () => {
    expect(formatTokenUsage({ prompt_tokens: 313, completion_tokens: 652, total_tokens: 965, queue_time: 0.28 }))
      .toBe('313 prompt · 652 completion · 965 total tokens');
  });

  it('handles partial usage', () => {
    expect(formatTokenUsage({ total_tokens: 42 })).toBe('42 total tokens');
    expect(formatTokenUsage({ prompt_tokens: 5 })).toBe('5 prompt tokens');
  });

  it('reports unknown honestly for missing/empty usage', () => {
    expect(formatTokenUsage(null)).toBe('tokens not reported');
    expect(formatTokenUsage(undefined)).toBe('tokens not reported');
    expect(formatTokenUsage({})).toBe('tokens not reported');
    expect(formatTokenUsage('nope')).toBe('tokens not reported');
  });
});
