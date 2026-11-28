import { computed } from 'vue';
import { useQuery } from '@tanstack/vue-query';
import { getGoogleSignInStatus } from '../api/googleSignIn';
import { useSession } from './useSession';

export function useGoogleSignIn() {
  const session = useSession();
  return useQuery({
    queryKey: computed(() => ['google-sign-in', session.context.value?.account_id]),
    queryFn: ({ signal }) => getGoogleSignInStatus(signal),
    retry: false,
  });
}
