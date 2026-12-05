import { expect, it } from 'vitest';
import { icpTagGroups } from '@/features/profile/lib/profileFormatting';

const base = {
  id: 'icp-1',
  business_id: 'business-1',
  name: 'Seed-stage SaaS',
  industries: [],
  company_sizes: [],
  geographies: [],
  exclusions: [],
  created_at: '2026-11-01',
  updated_at: '2026-11-01',
};

it('groups each populated ICP dimension into readable tags', () => {
  expect(
    icpTagGroups({
      ...base,
      industries: [{ name: 'Software' }, { name: 'HR Tech' }],
      company_sizes: [{ band: '11-100' }],
      geographies: [{ kind: 'country', value: 'NL' }],
      exclusions: [
        { kind: 'industry', name: 'Gambling' },
        { kind: 'company', company_id: 'c-1' },
      ],
    } as never),
  ).toEqual([
    { label: 'Industries', tags: ['Software', 'HR Tech'] },
    { label: 'Company size', tags: ['11-100 employees'] },
    { label: 'Locations', tags: ['NL'] },
    { label: 'Excluding', tags: ['Gambling', 'A specific company'] },
  ]);
});

it('omits empty dimensions', () => {
  expect(icpTagGroups(base as never)).toEqual([]);
});
