import { flushPromises, mount } from '@vue/test-utils';
import { afterEach, expect, it, vi } from 'vitest';
import { createMemoryHistory, createRouter } from 'vue-router';
import PrimeVue from 'primevue/config';
import LoginPage from '../../src/features/session/pages/LoginPage.vue';
import { useSession } from '../../src/features/session/composables/useSession';

afterEach(() => {
  useSession().clear();
  vi.unstubAllGlobals();
});

it('submits only email once and preserves it after rejected sign-in', async () => {
  let finish!: (value: Response) => void;
  const fetch = vi.fn<(url: string, options?: RequestInit) => Promise<Response>>(
    () => new Promise<Response>((resolve) => (finish = resolve)),
  );
  vi.stubGlobal('fetch', fetch);
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/login', component: LoginPage }],
  });
  await router.push('/login?method=username');
  const wrapper = mount(LoginPage, { global: { plugins: [router, PrimeVue] } });
  const email = wrapper.get<HTMLInputElement>('#login-email');
  expect(email.attributes('type')).toBe('email');
  expect(email.attributes('autocomplete')).toBe('username');
  expect(wrapper.text()).not.toContain('Sign in with username');
  await email.setValue('ada@example.test');
  await wrapper.get('#login-password').setValue('wrong-password');
  await wrapper.get('form').trigger('submit');
  await wrapper.get('form').trigger('submit');
  expect(fetch).toHaveBeenCalledTimes(1);
  const [[url, options] = []] = fetch.mock.calls;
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
