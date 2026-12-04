import { type Ref } from 'vue';
import { useMutation, useQueryClient } from '@tanstack/vue-query';
import { useSession } from '../../session/composables/useSession';
import { updateAccount } from '../../configuration/account/api/updateAccount';
import { updateBusinessProfile } from '../api/updateBusinessProfile';
import type { businessCardChanges } from '../forms/businessCardDraft';

type BusinessCardChanges = ReturnType<typeof businessCardChanges>;

// Business first, then the person; either way the setup is re-read so the page shows what persisted.
export function useBusinessCardSave(identity: Ref<string>) {
  const session = useSession();
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (changes: BusinessCardChanges) => {
      if (changes.business) await updateBusinessProfile(changes.business);
      if (changes.account) await updateAccount(changes.account);
    },
    retry: false,
    onMutate: () => ({
      identity: identity.value,
      accountId: session.context.value?.account_id,
      userId: session.context.value?.user_id,
    }),
    onSettled: async (_result, _failure, _changes, scope) => {
      if (!scope || scope.identity !== identity.value) return;
      await Promise.all([
        client.invalidateQueries({ queryKey: ['business-setup', scope.identity] }),
        client.invalidateQueries({ queryKey: ['account', scope.accountId, scope.userId] }),
        client.invalidateQueries({
          queryKey: ['business-profile', scope.accountId, scope.userId],
        }),
      ]);
    },
  });
}
