import { flushPromises, mount } from '@vue/test-utils';
import { afterEach, expect, it, vi } from 'vitest';
import { createMemoryHistory, createRouter } from 'vue-router';
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query';
import PrimeVue from 'primevue/config';
import LoginPage from '../../src/features/session/pages/LoginPage.vue';
import { useSession } from '../../src/features/session/composables/useSession';

afterEach(() => {
  useSession().clear();
  vi.unstubAllGlobals();
});

async function renderLogin(path: string) {
  const client = new QueryClient();
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/login', component: LoginPage }],
  });
  await router.push(path);
  const wrapper = mount(LoginPage, {
    global: { plugins: [router, PrimeVue, [VueQueryPlugin, { queryClient: client }]] },
  });
  await flushPromises();
  return wrapper;
}

it('submits only email once and preserves it after rejected sign-in', async () => {
  let finish!: (value: Response) => void;
  const fetch = vi.fn<(url: string, options?: RequestInit) => Promise<Response>>((url) =>
    url === '/api/v1/auth/google'
      ? Promise.resolve(Response.json({ enabled: false, linked: false }))
      : new Promise<Response>((resolve) => (finish = resolve)),
  );
  vi.stubGlobal('fetch', fetch);
  const wrapper = await renderLogin('/login?method=username');
  const email = wrapper.get<HTMLInputElement>('#login-email');
  expect(email.attributes('type')).toBe('email');
  expect(email.attributes('autocomplete')).toBe('username');
  expect(wrapper.text()).not.toContain('Sign in with username');
  expect(wrapper.find('a[href="/api/v1/auth/google/start"]').exists()).toBe(false);
  await email.setValue('ada@example.test');
  await wrapper.get('#login-password').setValue('wrong-password');
  await wrapper.get('form').trigger('submit');
  await wrapper.get('form').trigger('submit');
  const loginCalls = fetch.mock.calls.filter(([url]) => url === '/api/v1/sessions');
  expect(loginCalls).toHaveLength(1);
  const [[url, options] = []] = loginCalls;
  expect(url).toBe('/api/v1/sessions');
  expect(JSON.parse(String(options?.body))).toEqual({
    email: 'ada@example.test',
    password: 'wrong-password',
  });
  finish(
    Response.json(
      { error: { code: 'authentication_required', message: 'Request could not be completed' } },
      { status: 401 },
    ),
  );
  await flushPromises();
  expect(wrapper.text()).toContain('Check your email and password');
  expect(wrapper.text()).toContain('verify your email first');
  expect(email.element.value).toBe('ada@example.test');
  expect((wrapper.get('#login-password').element as HTMLInputElement).value).toBe('');
});

it('links to Google sign-in when enabled and explains a failed attempt', async () => {
  vi.stubGlobal('fetch', () => Promise.resolve(Response.json({ enabled: true, linked: false })));
  const wrapper = await renderLogin('/login?google=failed');

  const google = wrapper.get('a[href="/api/v1/auth/google/start"]');
  expect(google.get('img').attributes('alt')).toBe('Sign in with Google');
  expect(wrapper.get('[role="alert"]').text()).toContain('Google sign-in could not be completed');
  expect(wrapper.find('#login-email').exists()).toBe(true);
});
