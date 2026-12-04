import { expect, it } from 'vitest';
import {
  matchingSetupDraft,
  matchingSetupRequest,
} from '@/features/profile/forms/matchingSetupDraft';
import type { BusinessSetup } from '@/features/profile/models/businessSetup';

const icp = {
  id: 'icp-1',
  business_id: 'business-1',
  name: 'Seed-stage SaaS',
  industries: [{ name: 'Software' }],
  company_sizes: [],
  geographies: [],
  exclusions: [],
  created_at: '2026-11-01',
  updated_at: '2026-11-01',
};
const saved = {
  business: { id: 'business-1', owner_user_id: 'user-1', name: 'Fluke Design' },
  user: { id: 'user-1', first_name: 'Craig', last_name: 'Phillips', email: 'c@example.com' },
  service_offering: { id: 'o-1', name: 'Services', description: 'Product design.' },
  ideal_client_profile: icp,
} as unknown as BusinessSetup;

it('starts from the saved service and ICP, or blanks when they are missing', () => {
  expect(matchingSetupDraft(saved)).toEqual({
    business_name: 'Fluke Design',
    service_description: 'Product design.',
    ideal_client_profile: {
      name: 'Seed-stage SaaS',
      industries: [{ name: 'Software' }],
      company_sizes: [],
      geographies: [],
      exclusions: [],
    },
  });
  expect(
    matchingSetupDraft({
      ...saved,
      business: { ...saved.business, name: null },
      service_offering: null,
      ideal_client_profile: null,
    }),
  ).toEqual({
    business_name: '',
    service_description: '',
    ideal_client_profile: {
      name: '',
      industries: [],
      company_sizes: [],
      geographies: [],
      exclusions: [],
    },
  });
});

it('keeps the saved identity and sends the edited service and ICP, never the email', () => {
  const draft = matchingSetupDraft(saved);
  draft.service_description = '  Research and design. ';
  draft.business_name = ' Fluke Studio ';
  const request = matchingSetupRequest(saved, draft);
  expect(request).toEqual({
    business_name: 'Fluke Studio',
    your_name: 'Craig Phillips',
    service_description: 'Research and design.',
    ideal_client_profile: draft.ideal_client_profile,
  });
  expect(request).not.toHaveProperty('email');
});

it('names a new ICP for the backend when the profile offers no name input', () => {
  const draft = matchingSetupDraft({ ...saved, ideal_client_profile: null });
  expect(matchingSetupRequest(saved, draft).ideal_client_profile.name).toBe('Ideal clients');
});
