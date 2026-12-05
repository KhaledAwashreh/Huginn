import { expect, it } from 'vitest';
import {
  businessCardChanges,
  businessCardDraft,
  missingBusinessCardFields,
} from '@/features/profile/forms/businessCardDraft';
import type { BusinessSetup } from '@/features/profile/models/businessSetup';

const saved = {
  business: {
    id: 'business-1',
    owner_user_id: 'user-1',
    name: 'Fluke Design',
    tagline: null,
    website: 'fluke.design',
    location: 'Haarlem, Netherlands',
    description: null,
    capabilities: [{ name: 'Research' }],
    created_at: '2026-11-01',
    updated_at: '2026-11-01',
  },
  user: { id: 'user-1', first_name: 'Craig', last_name: 'Phillips', email: 'c@example.com' },
  service_offering: null,
  ideal_client_profile: null,
} as unknown as BusinessSetup;

it('starts from the saved card values with blanks for unset fields', () => {
  expect(businessCardDraft(saved)).toEqual({
    first_name: 'Craig',
    last_name: 'Phillips',
    business_name: 'Fluke Design',
    tagline: '',
    location: 'Haarlem, Netherlands',
  });
});

it('sends nothing when the card is unchanged', () => {
  expect(businessCardChanges(saved, businessCardDraft(saved))).toEqual({
    account: null,
    business: null,
  });
});

it('splits changes between the account and the business, trimmed, clearing blanks', () => {
  const draft = {
    ...businessCardDraft(saved),
    first_name: ' Craig ',
    last_name: 'Phillips-Smith',
    tagline: '  Fractional design leadership ',
    location: ' ',
  };
  expect(businessCardChanges(saved, draft)).toEqual({
    account: { last_name: 'Phillips-Smith' },
    business: { tagline: 'Fractional design leadership', location: null },
  });
});

it('names the required card fields left blank', () => {
  expect(
    missingBusinessCardFields({
      ...businessCardDraft(saved),
      first_name: ' ',
      business_name: '',
    }),
  ).toEqual(['first_name', 'business_name']);
});
