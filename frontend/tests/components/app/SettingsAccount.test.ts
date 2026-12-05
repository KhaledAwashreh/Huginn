import { flushPromises, mount } from '@vue/test-utils';
import PrimeVue from 'primevue/config';
import { beforeEach, expect, it, vi } from 'vitest';
import { createMemoryHistory, createRouter } from 'vue-router';
import SettingsDialog from '@/app/components/SettingsDialog.vue';
import type { components } from '@/api/generated/schema';

const user: components['schemas']['UserResponse'] = {
  id: 'user-1',
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
  first_name: 'Ada',
  last_name: 'Lovelace',
  email: 'ada@example.com',
  phone_number: '+12025550123',
  country_of_residence: 'GB',
  timezone: 'Europe/London',
};
const save = vi.hoisted(() => vi.fn());
const account = vi.hoisted(() => ({
  data: { value: null as unknown },
  isPending: { value: false },
  isError: { value: false },
  isFetching: { value: false },
  refetch: vi.fn(),
}));
vi.mock('@/features/configuration/account/composables/useAccount', () => ({
  useAccount: () => ({ account, save: { mutateAsync: save, isPending: { value: false } } }),
}));
beforeEach(() => {
  account.data.value = user;
  account.isError.value = false;
  account.refetch.mockReset();
});
vi.mock('@/features/session/composables/useSession', () => ({
  useSession: () => ({ isAdministrator: { value: false }, isAuthenticated: { value: true } }),
}));

async function renderSettings() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/', component: { template: '<div />' } }],
  });
  await router.push('/');
  return mount(SettingsDialog, {
    props: { visible: true, section: 'account' },
    global: {
      plugins: [PrimeVue, router],
      stubs: {
        Dialog: { props: ['visible'], template: '<div v-if="visible"><slot /></div>' },
        AccountSecurityPanel: true,
      },
    },
  });
}

it('lists Account before Security and saves a change from the Account section', async () => {
  save.mockResolvedValueOnce({ ...user, first_name: 'Augusta' });
  const settings = await renderSettings();

  expect(settings.findAll('.settings-nav-item').map((item) => item.text())).toEqual([
    'Account',
    'Security',
  ]);
  expect(settings.get('#settings-title').text()).toBe('Account');
  await settings.get('#account-first-name').setValue('Augusta');
  await settings.get('form').trigger('submit');
  await flushPromises();
  expect(save).toHaveBeenCalledWith({ first_name: 'Augusta' });
});

it('offers a retry when the account details fail to load', async () => {
  account.data.value = null;
  account.isError.value = true;
  const settings = await renderSettings();

  expect(settings.text()).toContain('Account details could not be loaded.');
  expect(settings.text()).not.toContain('Reload');
  const retry = settings.findAll('button').filter((button) => button.text() === 'Retry account');
  expect(retry).toHaveLength(1);
  await retry[0]?.trigger('click');
  expect(account.refetch).toHaveBeenCalledOnce();
});
