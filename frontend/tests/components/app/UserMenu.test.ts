import { mount } from '@vue/test-utils';
import { beforeEach, expect, it, vi } from 'vitest';
import { createMemoryHistory, createRouter } from 'vue-router';
import UserMenu from '@/app/components/UserMenu.vue';

const account = vi.hoisted(() => ({
  value: { first_name: '', last_name: '', email: 'ada@example.test' },
}));
vi.mock('@/features/configuration/account/composables/useAccount', () => ({
  useAccount: () => ({ account: { data: account } }),
}));
vi.mock('@/features/session/composables/useSession', () => ({
  useSession: () => ({ isAdministrator: { value: false } }),
}));

async function renderMenu() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/', component: { template: '<div />' } }],
  });
  await router.push('/');
  return mount(UserMenu, {
    global: {
      plugins: [router],
      stubs: {
        Menu: {
          props: ['model'],
          template: `<div><slot name="start" /><button
            v-for="item in model.filter((entry) => !entry.separator)"
            :key="item.label"
            class="menu-item"
            :disabled="item.disabled"
            @click="item.command()"
          ><span class="menu-label">{{ item.label }}</span><span
            v-if="item.hint"
            class="menu-hint"
          >{{ item.hint }}</span></button></div>`,
        },
      },
    },
  });
}

beforeEach(() => {
  account.value.first_name = '';
  account.value.last_name = '';
});

it('uses the full name and initials with whitespace removed', async () => {
  account.value.first_name = ' Ada ';
  account.value.last_name = ' Lovelace ';
  const menu = await renderMenu();

  expect(menu.get('.visually-hidden').text()).toBe('Ada Lovelace');
  expect(menu.get('.avatar').text()).toBe('AL');
  expect(menu.get('.identity-name').text()).toBe('Ada Lovelace');
  menu.unmount();
});

it('labels the menu for an account without a display name', async () => {
  const menu = await renderMenu();

  expect(menu.get('.visually-hidden').text()).toBe('Your account');
  expect(menu.find('.avatar svg').exists()).toBe(true);
  menu.unmount();
});

it('shows the avatar, name and email, then Settings, which opens the Account section', async () => {
  account.value.first_name = 'Ada';
  account.value.last_name = 'Lovelace';
  const menu = await renderMenu();

  expect(menu.get('.identity .avatar').text()).toBe('AL');
  expect(menu.get('.identity-name').text()).toBe('Ada Lovelace');
  expect(menu.get('.identity-email').text()).toBe('ada@example.test');
  expect(menu.findAll('.menu-item').map((item) => item.get('.menu-label').text())).toEqual([
    'Settings',
    'Dark mode',
    'Sign out',
  ]);
  await menu.get('.menu-item').trigger('click');
  expect(menu.emitted('open')).toEqual([['account']]);
  menu.unmount();
});

it('shows Dark mode disabled as coming soon until every screen supports it', async () => {
  const menu = await renderMenu();
  const darkMode = menu
    .findAll('.menu-item')
    .find((item) => item.get('.menu-label').text() === 'Dark mode');

  expect(darkMode?.attributes('disabled')).toBeDefined();
  expect(darkMode?.get('.menu-hint').text()).toBe('Coming soon');
  expect(document.documentElement.classList.contains('dark')).toBe(false);
  menu.unmount();
});
