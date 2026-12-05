import { type Ref } from 'vue';
import { useMutation, useQueryClient } from '@tanstack/vue-query';
import { useSession } from '../../session/composables/useSession';
import { updateAccount } from '../../configuration/account/api/updateAccount';
import { updateBusinessProfile } from '../api/updateBusinessProfile';
import type { businessCardChanges } from '../forms/businessCardDraft';
import type { BusinessSetup } from '../models/businessSetup';

type BusinessCardChanges = ReturnType<typeof businessCardChanges>;

// Business first, then the person. Each confirmed PATCH goes into the cache before the setup
// is re-read, so a failed re-read can't leave a stale name for the next setup PUT to send.
export function useBusinessCardSave(identity: Ref<string>) {
  const session = useSession();
  const client = useQueryClient();
  function scopeNow() {
    return {
      identity: identity.value,
      accountId: session.context.value?.account_id,
      userId: session.context.value?.user_id,
    };
  }
  type Scope = ReturnType<typeof scopeNow>;
  async function keep(scope: Scope, update: (saved: BusinessSetup) => BusinessSetup) {
    const setupKey = ['business-setup', scope.identity];
    await client.cancelQueries({ queryKey: setupKey, exact: true });
    if (scope.identity !== identity.value) return;
    client.setQueryData<BusinessSetup>(setupKey, (saved) => saved && update(saved));
  }
  return useMutation({
    mutationFn: async (changes: BusinessCardChanges) => {
      const scope = scopeNow();
      if (changes.business) {
        const business = await updateBusinessProfile(changes.business);
        await keep(scope, (saved) => ({ ...saved, business }));
      }
      if (changes.account) {
        // The request carries the current session, so never send it for a different one.
        if (scope.identity !== identity.value) throw new Error('The session changed.');
        const user = await updateAccount(changes.account);
        await keep(scope, (saved) => ({ ...saved, user }));
      }
    },
    retry: false,
    onMutate: scopeNow,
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
