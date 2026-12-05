import { flushPromises, mount } from '@vue/test-utils';
import { defineComponent, ref } from 'vue';
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query';
import { expect, it, vi } from 'vitest';
import { useAccount } from '@/features/configuration/account/composables/useAccount';

const state = vi.hoisted(() => ({ request: vi.fn() }));
vi.mock('@/api/client', () => ({ apiRequest: state.request, configureApiClient: vi.fn() }));
vi.mock('@/features/session/composables/useSession', () => ({
  useSession: () => ({
    context: ref({ account_id: 'account-1', user_id: 'user-1', csrf_token: 'csrf' }),
  }),
}));

it('marks the cached business setup stale after an account save, so its name is not reused', async () => {
  const user = { id: 'user-1', first_name: 'Augusta', last_name: 'Lovelace' };
  state.request.mockResolvedValue(user);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const setupKey = ['business-setup', 'account-1:user-1:csrf'];
  client.setQueryData(setupKey, { user: { ...user, first_name: 'Ada' } });
  const hook: { save?: ReturnType<typeof useAccount>['save'] } = {};
  mount(
    defineComponent({
      setup() {
        hook.save = useAccount().save;
        return () => null;
      },
    }),
    { global: { plugins: [[VueQueryPlugin, { queryClient: client }]] } },
  );
  await flushPromises();

  await hook.save?.mutateAsync({ first_name: 'Augusta' });
  expect(state.request).toHaveBeenCalledWith('/api/v1/me', {
    method: 'PATCH',
    body: { first_name: 'Augusta' },
  });
  await flushPromises();

  expect(client.getQueryState(setupKey)?.isInvalidated).toBe(true);
});
