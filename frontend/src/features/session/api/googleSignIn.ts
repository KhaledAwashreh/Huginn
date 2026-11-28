import { apiRequest } from '../../../api/client';
import type { components } from '../../../api/generated/schema';

export const googleSignInStartPath = '/api/v1/auth/google/start';

export function getGoogleSignInStatus(
  signal: AbortSignal,
): Promise<components['schemas']['GoogleSignInStatus']> {
  return apiRequest('/api/v1/auth/google', { signal, anonymous: true });
}

export function requestGoogleLink(): Promise<components['schemas']['GoogleLinkResponse']> {
  return apiRequest('/api/v1/auth/google/link', { method: 'POST' });
}
