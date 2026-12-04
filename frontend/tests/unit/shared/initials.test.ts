import { expect, it } from 'vitest';
import { initials } from '@/shared/lib/initials';

it('takes the first character of each non-blank name part, upper-cased', () => {
  expect(initials(['craig', ' Phillips '])).toBe('CP');
  expect(initials(['Zoë', ''])).toBe('Z');
  expect(initials([])).toBe('');
});

it('keeps a character outside the basic plane whole', () => {
  expect(initials(['𝒜da', 'Lovelace'])).toBe('𝒜L');
});
