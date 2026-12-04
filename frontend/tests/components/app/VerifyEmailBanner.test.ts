import { mount } from '@vue/test-utils';
import PrimeVue from 'primevue/config';
import { expect, it, vi } from 'vitest';
import VerifyEmailBanner from '@/app/components/VerifyEmailBanner.vue';

const security = vi.hoisted(() => ({
  value: undefined as { email_verified: boolean } | undefined,
}));
vi.mock('@/features/account-lifecycle/composables/useAccountSecurity', () => ({
  useAccountSecurity: () => ({ data: security }),
}));

function renderBanner() {
  return mount(VerifyEmailBanner, { global: { plugins: [PrimeVue] } });
}

it('asks an unverified account to verify and opens Security', async () => {
  security.value = { email_verified: false };
  const banner = renderBanner();

  expect(banner.get('[role="region"]').attributes('aria-label')).toBe('Email verification');
  expect(banner.text()).toContain(
    'Verify your email in Security before your first weekly recommendations.',
  );
  await banner.get('button[aria-label="Open Security"]').trigger('click');
  expect(banner.emitted('openSecurity')).toHaveLength(1);
});

it('stays hidden while security is loading and once the email is verified', () => {
  security.value = undefined;
  expect(renderBanner().html()).not.toContain('Verify your email');
  security.value = { email_verified: true };
  expect(renderBanner().html()).not.toContain('Verify your email');
});
