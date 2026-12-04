import {
  createIdealClientProfileDraft,
  type IdealClientProfileDraft,
} from '../../configuration/ideal-client-profiles/forms/idealClientProfileDraft';
import type { BusinessSetup, BusinessSetupRequest } from '../models/businessSetup';

// Services and ICP are saved together because matching needs both, plus a business name
// (business setup PUT); the dialog asks only for the parts not yet saved.
export type MatchingSection = 'services' | 'icp';

// The profile offers no ICP name input; the backend still requires one.
export const DEFAULT_ICP_NAME = 'Ideal clients';

export interface MatchingSetupDraft {
  business_name: string;
  service_description: string;
  ideal_client_profile: IdealClientProfileDraft;
}

export function matchingSetupDraft(saved: BusinessSetup): MatchingSetupDraft {
  return {
    business_name: saved.business.name ?? '',
    service_description: saved.service_offering?.description ?? '',
    ideal_client_profile: createIdealClientProfileDraft(saved.ideal_client_profile),
  };
}

export function matchingSetupRequest(
  saved: BusinessSetup,
  draft: MatchingSetupDraft,
): BusinessSetupRequest {
  return {
    business_name: draft.business_name.trim(),
    your_name: `${saved.user.first_name} ${saved.user.last_name}`.trim(),
    service_description: draft.service_description.trim(),
    ideal_client_profile: {
      ...createIdealClientProfileDraft(draft.ideal_client_profile),
      name: draft.ideal_client_profile.name.trim() || DEFAULT_ICP_NAME,
    },
  };
}
