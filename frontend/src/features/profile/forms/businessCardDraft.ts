import type { UpdateAccountRequest } from '../../configuration/account/api/updateAccount';
import type { BusinessProfileUpdateRequest } from '../api/updateBusinessProfile';
import type { BusinessSetup } from '../models/businessSetup';
import { createBusinessProfileDraft } from './businessProfileDraft';
import { serializeBusinessProfilePatch } from './serializeBusinessProfilePatch';

export interface BusinessCardDraft {
  first_name: string;
  last_name: string;
  business_name: string;
  tagline: string;
  location: string;
}

export type BusinessCardRequiredField = 'first_name' | 'last_name' | 'business_name';

export function businessCardDraft(saved: BusinessSetup): BusinessCardDraft {
  return {
    first_name: saved.user.first_name,
    last_name: saved.user.last_name,
    business_name: saved.business.name ?? '',
    tagline: saved.business.tagline ?? '',
    location: saved.business.location ?? '',
  };
}

export function missingBusinessCardFields(draft: BusinessCardDraft): BusinessCardRequiredField[] {
  return (['first_name', 'last_name', 'business_name'] as const).filter(
    (field) => !draft[field].trim(),
  );
}

// The card spans two records: the person (PATCH /me) and the business (PATCH /me/business).
export function businessCardChanges(
  saved: BusinessSetup,
  draft: BusinessCardDraft,
): { account: UpdateAccountRequest | null; business: BusinessProfileUpdateRequest | null } {
  const account: UpdateAccountRequest = {};
  for (const field of ['first_name', 'last_name'] as const) {
    const next = draft[field].trim();
    if (next !== saved.user[field]) account[field] = next;
  }
  const business = serializeBusinessProfilePatch(saved.business, {
    ...createBusinessProfileDraft(saved.business),
    name: draft.business_name,
    tagline: draft.tagline,
    location: draft.location,
  });
  return { account: Object.keys(account).length ? account : null, business };
}
