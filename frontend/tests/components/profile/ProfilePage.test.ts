import { flushPromises, mount } from '@vue/test-utils';
import { reactive, ref } from 'vue';
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query';
import PrimeVue from 'primevue/config';
import { beforeEach, expect, it, vi } from 'vitest';
import { ApiError } from '@/api/apiError';
import IndustryRows from '@/features/configuration/ideal-client-profiles/components/IndustryRows.vue';
import CompanySizeRows from '@/features/configuration/ideal-client-profiles/components/CompanySizeRows.vue';
import GeographyRows from '@/features/configuration/ideal-client-profiles/components/GeographyRows.vue';
import ExclusionRows from '@/features/configuration/ideal-client-profiles/components/ExclusionRows.vue';
import ProfilePage from '@/features/profile/pages/ProfilePage.vue';
import { openSettingsKey } from '@/shared/navigation/settingsSections';

type Database = {
  business: Record<string, unknown>;
  user: Record<string, unknown>;
  service_offering: Record<string, unknown> | null;
  ideal_client_profile: Record<string, unknown> | null;
};
const state = vi.hoisted(() => ({
  request: vi.fn(),
  session: { value: null as unknown },
  security: { value: { email_verified: true } as { email_verified: boolean } },
  db: null as unknown as Database,
}));
vi.mock('@/features/account-lifecycle/composables/useAccountSecurity', () => ({
  useAccountSecurity: () => ({ data: state.security, isPending: { value: false } }),
}));
vi.mock('@/api/client', () => ({ apiRequest: state.request, configureApiClient: vi.fn() }));
vi.mock('@/features/session/composables/useSession', () => ({
  useSession: () => ({ context: state.session }),
}));
vi.mock(
  '@/features/configuration/ideal-client-profiles/composables/useConfigurationOptions',
  () => ({
    useConfigurationOptions: () => ({
      data: { value: { industries: [], countries: [], company_sizes: [] } },
      isPending: { value: false },
      isError: { value: false },
    }),
  }),
);
const icp = {
  id: 'icp-1',
  business_id: 'business-1',
  name: 'Engineering teams',
  industries: [{ name: 'Software' }],
  company_sizes: [{ band: '11-100' }],
  geographies: [],
  exclusions: [],
  created_at: '2026-11-01',
  updated_at: '2026-11-01',
};
const saved = {
  business: {
    id: 'business-1',
    owner_user_id: 'user-1',
    name: 'Fluke Design',
    tagline: 'Fractional design leadership',
    website: null,
    location: 'Haarlem, Netherlands',
    description: null,
    capabilities: null,
  },
  user: { id: 'user-1', first_name: 'Craig', last_name: 'Phillips', email: 'craig@example.com' },
  service_offering: {
    id: 'offering-1',
    name: 'Services',
    description: 'Product design for startups.',
  },
  ideal_client_profile: icp as typeof icp | null,
};
const setupKey = ['business-setup', 'account-1:user-1:csrf'];

function setup() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const openSettings = vi.fn();
  const wrapper = mount(ProfilePage, {
    attachTo: document.body,
    global: {
      plugins: [PrimeVue, [VueQueryPlugin, { queryClient: client }]],
      provide: { [openSettingsKey]: openSettings },
      stubs: {
        Dialog: {
          props: ['visible', 'header'],
          emits: ['update:visible'],
          template:
            '<div v-if="visible" role="dialog" :aria-label="header"><button type="button" class="dialog-close" @click="$emit(\'update:visible\', false)" /><slot /></div>',
        },
      },
    },
  });
  return { wrapper, client, openSettings };
}
// Text a sighted user sees: screen-reader-only labels are dropped.
function visibleText(element: Element): string {
  const copy = element.cloneNode(true) as Element;
  copy.querySelectorAll('.visually-hidden').forEach((hidden) => hidden.remove());
  return copy.textContent ?? '';
}
const writes = () => state.request.mock.calls.filter(([, options]) => options?.method);

beforeEach(() => {
  vi.resetAllMocks();
  state.security.value = { email_verified: true };
  state.db = structuredClone(saved);
  state.session = ref({ account_id: 'account-1', user_id: 'user-1', csrf_token: 'csrf' });
  state.request.mockImplementation(async (path, options) => {
    const db = state.db;
    if (path === '/api/v1/me/business/setup') {
      if (options?.method === 'PUT') {
        db.service_offering = {
          ...saved.service_offering,
          description: options.body.service_description,
        };
        db.ideal_client_profile = { ...icp, ...options.body.ideal_client_profile };
      }
      return structuredClone(db);
    }
    if (path === '/api/v1/me/business' && options?.method === 'PATCH') {
      Object.assign(db.business, options.body);
      return structuredClone(db.business);
    }
    if (path === '/api/v1/me' && options?.method === 'PATCH') {
      Object.assign(db.user, options.body);
      return structuredClone(db.user);
    }
    throw new Error('Unexpected API request: ' + path);
  });
});

it('reads as a page at rest: card, services, then ICP tags, with no inputs and no email', async () => {
  const { wrapper } = setup();
  await flushPromises();
  expect(wrapper.findAll('input, textarea, select')).toHaveLength(0);
  const sections = wrapper.findAll('section').map((section) => section.attributes('aria-label'));
  expect(sections).toEqual(['Business card', 'Services', 'Ideal clients']);
  const card = wrapper.get('section[aria-label="Business card"]');
  expect(card.text()).toContain('Craig Phillips');
  expect(card.text()).toContain('Fluke Design');
  expect(card.text()).toContain('Fractional design leadership');
  expect(card.text()).toContain('Haarlem, Netherlands');
  expect(card.text()).not.toContain('Open to matches');
  expect(card.get('.profile-avatar').text()).toBe('CP');
  expect(wrapper.get('section[aria-label="Services"]').text()).toContain(
    'Product design for startups.',
  );
  const tags = wrapper.get('section[aria-label="Ideal clients"]');
  expect(tags.text()).toContain('Software');
  expect(tags.text()).toContain('11-100 employees');
  expect(wrapper.text()).not.toContain('craig@example.com');
  expect(wrapper.text()).not.toMatch(/Account email|Save profile/);
});

it('edits only the business card in its own modal and updates the page', async () => {
  const { wrapper } = setup();
  await flushPromises();
  await wrapper.get('button[aria-label="Edit business card"]').trigger('click');
  const dialog = wrapper.get('[role="dialog"]');
  expect(dialog.find('#service-description').exists()).toBe(false);
  expect(dialog.get('#card-first-name').element).toHaveProperty('value', 'Craig');
  await dialog.get('#card-tagline').setValue('Design leadership for B2B SaaS');
  await dialog.get('form').trigger('submit');
  await flushPromises();
  expect(writes()).toEqual([
    [
      '/api/v1/me/business',
      { method: 'PATCH', body: { tagline: 'Design leadership for B2B SaaS' } },
    ],
  ]);
  expect(wrapper.find('[role="dialog"]').exists()).toBe(false);
  expect(wrapper.get('section[aria-label="Business card"]').text()).toContain(
    'Design leadership for B2B SaaS',
  );
  expect(wrapper.text()).toContain('Business card saved.');
});

it('saves a changed name to the account and refuses a blank required field', async () => {
  const { wrapper } = setup();
  await flushPromises();
  await wrapper.get('button[aria-label="Edit business card"]').trigger('click');
  await wrapper.get('#card-business-name').setValue(' ');
  await wrapper.get('[role="dialog"] form').trigger('submit');
  await flushPromises();
  expect(writes()).toHaveLength(0);
  expect(wrapper.get('#card-business-name').attributes('aria-invalid')).toBe('true');
  await wrapper.get('#card-business-name').setValue('Fluke Design');
  await wrapper.get('#card-last-name').setValue('Phillips-Smith');
  await wrapper.get('[role="dialog"] form').trigger('submit');
  await flushPromises();
  expect(writes()).toEqual([
    ['/api/v1/me', { method: 'PATCH', body: { last_name: 'Phillips-Smith' } }],
  ]);
  expect(wrapper.get('section[aria-label="Business card"]').text()).toContain(
    'Craig Phillips-Smith',
  );
});

it('closes the business card without a write or a saved notice when nothing changed', async () => {
  const { wrapper } = setup();
  await flushPromises();
  await wrapper.get('button[aria-label="Edit business card"]').trigger('click');
  await wrapper.get('[role="dialog"] form').trigger('submit');
  await flushPromises();
  expect(writes()).toHaveLength(0);
  expect(wrapper.find('[role="dialog"]').exists()).toBe(false);
  expect(wrapper.text()).not.toContain('Business card saved.');
});

it('edits only the services, keeping the saved identity and ICP', async () => {
  const { wrapper, client } = setup();
  await flushPromises();
  const invalidate = vi.spyOn(client, 'invalidateQueries');
  await wrapper.get('button[aria-label="Edit services"]').trigger('click');
  expect(wrapper.find('#icp-name').exists()).toBe(false);
  await wrapper.get('#service-description').setValue('Research and product design.');
  await wrapper.get('[role="dialog"] form').trigger('submit');
  await flushPromises();
  expect(writes()).toEqual([
    [
      '/api/v1/me/business/setup',
      {
        method: 'PUT',
        body: {
          business_name: 'Fluke Design',
          your_name: 'Craig Phillips',
          service_description: 'Research and product design.',
          ideal_client_profile: {
            name: 'Engineering teams',
            industries: [{ name: 'Software' }],
            company_sizes: [{ band: '11-100' }],
            geographies: [],
            exclusions: [],
          },
        },
      },
    ],
  ]);
  expect(wrapper.find('[role="dialog"]').exists()).toBe(false);
  expect(wrapper.get('section[aria-label="Services"]').text()).toContain(
    'Research and product design.',
  );
  expect(invalidate).toHaveBeenCalledWith({ queryKey: ['prospecting', 'account-1:user-1:csrf'] });
});

it.each([
  { section: 'industries', component: IndustryRows, row: { name: 'Healthcare' }, step: '' },
  { section: 'company_sizes', component: CompanySizeRows, row: { band: '101-1000' }, step: '' },
  {
    section: 'geographies',
    component: GeographyRows,
    row: { kind: 'country', value: 'GB' },
    step: '',
  },
  {
    section: 'exclusions',
    component: ExclusionRows,
    row: { kind: 'geography', geography: { kind: 'country', value: 'DE' } },
    step: 'Exclusions',
  },
])(
  'edits only the ICP and saves reactive $section selections as plain values',
  async ({ section, component, row, step }) => {
    const { wrapper } = setup();
    await flushPromises();
    await wrapper.get('button[aria-label="Edit ideal clients"]').trigger('click');
    expect(wrapper.find('#service-description').exists()).toBe(false);
    if (step) await wrapper.get('button[aria-label="Next"]').trigger('click');
    wrapper.getComponent(component).vm.$emit('update:modelValue', [reactive(row)]);
    await wrapper.get('[role="dialog"] form').trigger('submit');
    await flushPromises();
    const puts = writes();
    expect(puts).toHaveLength(1);
    expect(puts[0]?.[1].body.service_description).toBe('Product design for startups.');
    expect(puts[0]?.[1].body.ideal_client_profile[section]).toEqual([row]);
    expect(wrapper.find('[role="dialog"]').exists()).toBe(false);
    await wrapper.get('button[aria-label="Edit ideal clients"]').trigger('click');
    if (step) await wrapper.get('button[aria-label="Next"]').trigger('click');
    expect(wrapper.getComponent(component).props('modelValue')).toEqual([row]);
  },
);

it('opens services on step 1 and ideal clients on step 2 of one dialog', async () => {
  const { wrapper } = setup();
  await flushPromises();
  await wrapper.get('button[aria-label="Edit services"]').trigger('click');
  let dialog = wrapper.get('[role="dialog"]');
  expect(dialog.get('[aria-current="step"]').text()).toContain('Services');
  expect(dialog.find('#service-description').exists()).toBe(true);
  expect(dialog.findComponent(IndustryRows).exists()).toBe(false);
  await dialog.get('.dialog-close').trigger('click');
  await flushPromises();
  await wrapper.get('button[aria-label="Edit ideal clients"]').trigger('click');
  dialog = wrapper.get('[role="dialog"]');
  expect(dialog.get('[aria-current="step"]').text()).toContain('Clients');
  expect(dialog.findComponent(IndustryRows).exists()).toBe(true);
  expect(dialog.find('#service-description').exists()).toBe(false);
});

it('keeps each step to a heading, a description and its inputs', async () => {
  const { wrapper } = setup();
  await flushPromises();
  await wrapper.get('button[aria-label="Edit services"]').trigger('click');
  const dialog = wrapper.get('[role="dialog"]');
  expect(dialog.get('h3').text()).toBe('Services');
  expect(dialog.text()).toContain('What you do, the services you sell and the problems you solve.');
  expect(visibleText(dialog.element)).not.toMatch(/\(required\)|Matching needs/);
  await wrapper.get('button[aria-label="Next"]').trigger('click');
  expect(dialog.get('h3').text()).toBe('Clients');
  expect(dialog.find('#icp-name').exists()).toBe(false);
  for (const legend of ['Industries', 'Company size', 'Countries'])
    expect(dialog.findAll('legend').map((item) => item.text())).toContain(legend);
  expect(visibleText(dialog.element)).not.toMatch(
    /Collected industry options|Company size bands|Collected countries|Geographies|Recommendations will not filter|Company counts describe|Region filters/,
  );
  for (const id of ['icp-industries', 'icp-countries'])
    expect(dialog.get(`label[for="${id}"]`).classes()).toContain('visually-hidden');
  await wrapper.get('button[aria-label="Next"]').trigger('click');
  expect(dialog.get('h3').text()).toBe('Exclusions');
  expect(dialog.text()).toContain('not interested in working with');
  expect(visibleText(dialog.element)).not.toMatch(
    /Collected industries to exclude|Collected countries to exclude|Any matching company|Company search covers|Company counts describe|Region filters|No company exclusions selected/,
  );
  // Visually hidden labels keep every control named for screen readers.
  expect(dialog.get('label[for="icp-excluded-industries"]').classes()).toContain('visually-hidden');
});

it('keeps both steps in one draft when moving back and forth', async () => {
  const { wrapper } = setup();
  await flushPromises();
  await wrapper.get('button[aria-label="Edit ideal clients"]').trigger('click');
  wrapper.getComponent(IndustryRows).vm.$emit('update:modelValue', [{ name: 'Healthcare' }]);
  await wrapper.get('button[aria-label="Back"]').trigger('click');
  await wrapper.get('#service-description').setValue('Research and design.');
  await wrapper.get('button[aria-label="Next"]').trigger('click');
  expect(wrapper.getComponent(IndustryRows).props('modelValue')).toEqual([{ name: 'Healthcare' }]);
  await wrapper.get('[role="dialog"] form').trigger('submit');
  await flushPromises();
  expect(writes()).toHaveLength(1);
  expect(writes()[0]?.[1].body).toMatchObject({
    service_description: 'Research and design.',
    ideal_client_profile: { name: 'Engineering teams', industries: [{ name: 'Healthcare' }] },
  });
});

it('walks through services then ideal clients until matching has both', async () => {
  state.db.ideal_client_profile = null;
  const { wrapper } = setup();
  await flushPromises();
  expect(wrapper.get('section[aria-label="Ideal clients"]').text()).toContain(
    'Add the companies you want to work with.',
  );
  await wrapper.get('button[aria-label="Edit services"]').trigger('click');
  const dialog = wrapper.get('[role="dialog"]');
  expect(dialog.attributes('aria-label')).toBe('Set up matching');
  expect(dialog.find('#service-description').exists()).toBe(true);
  expect(dialog.find('button[aria-label="Save"]').exists()).toBe(false);
  await dialog.get('form').trigger('submit');
  await flushPromises();
  expect(writes()).toHaveLength(0);
  expect(dialog.find('#service-description').exists()).toBe(false);
  expect(dialog.get('[aria-current="step"]').text()).toContain('Clients');
  dialog.getComponent(IndustryRows).vm.$emit('update:modelValue', [{ name: 'Healthcare' }]);
  await dialog.get('form').trigger('submit');
  await flushPromises();
  expect(writes()).toHaveLength(0);
  expect(dialog.get('[aria-current="step"]').text()).toContain('Exclusions');
  await dialog.get('form').trigger('submit');
  await flushPromises();
  expect(writes()).toHaveLength(1);
  // Without a name input a new ICP gets a neutral name the backend requires.
  expect(writes()[0]?.[1].body.ideal_client_profile.name).toBe('Ideal clients');
  expect(wrapper.get('section[aria-label="Ideal clients"]').text()).toContain('Healthcare');
});

it('keeps exclusions on a third step of their own', async () => {
  const { wrapper } = setup();
  await flushPromises();
  await wrapper.get('button[aria-label="Edit ideal clients"]').trigger('click');
  expect(wrapper.findComponent(IndustryRows).exists()).toBe(true);
  expect(wrapper.findComponent(ExclusionRows).exists()).toBe(false);
  await wrapper.get('button[aria-label="Next"]').trigger('click');
  const dialog = wrapper.get('[role="dialog"]');
  expect(dialog.get('[aria-current="step"]').text()).toContain('Exclusions');
  expect(dialog.findComponent(ExclusionRows).exists()).toBe(true);
  expect(dialog.findComponent(IndustryRows).exists()).toBe(false);
  expect(dialog.find('button[aria-label="Next"]').exists()).toBe(false);
  // The step heading already says it; the legend stays only for screen readers.
  expect(dialog.get('legend').text()).toBe('Exclusions');
  expect(dialog.get('legend').classes()).toContain('visually-hidden');
});

it('returns to the services step when saving finds it incomplete', async () => {
  state.db.business.name = null;
  state.db.service_offering = null;
  const { wrapper } = setup();
  await flushPromises();
  await wrapper.get('button[aria-label="Edit ideal clients"]').trigger('click');
  const dialog = wrapper.get('[role="dialog"]');
  expect(dialog.get('[aria-current="step"]').text()).toContain('Clients');
  for (let step = 0; step < 2; step += 1) {
    await dialog.get('form').trigger('submit');
    await flushPromises();
  }
  expect(writes()).toHaveLength(0);
  expect(dialog.get('[aria-current="step"]').text()).toContain('Services');
  expect(dialog.get('#setup-business-name').attributes('aria-invalid')).toBe('true');
  expect(dialog.get('#service-description').attributes('aria-invalid')).toBe('true');
  await dialog.get('#setup-business-name').setValue('Fluke Design');
  await dialog.get('#service-description').setValue('Research.');
  for (let step = 0; step < 3; step += 1) {
    await dialog.get('form').trigger('submit');
    await flushPromises();
  }
  expect(writes()[0]?.[1].body).toMatchObject({
    business_name: 'Fluke Design',
    service_description: 'Research.',
  });
});

it('keeps the dialog and draft open after an uncertain failure without claiming success', async () => {
  const { wrapper } = setup();
  await flushPromises();
  await wrapper.get('button[aria-label="Edit services"]').trigger('click');
  state.request.mockRejectedValueOnce(new TypeError('network unavailable'));
  await wrapper.get('#service-description').setValue('Keep my service draft.');
  await wrapper.get('[role="dialog"] form').trigger('submit');
  await flushPromises();
  expect(wrapper.get('#service-description').element).toHaveProperty(
    'value',
    'Keep my service draft.',
  );
  expect(wrapper.text()).toContain('could not be confirmed');
  expect(wrapper.text()).not.toContain('saved.');
});

it('disables saving while the ICP selects and excludes the same value', async () => {
  state.db.ideal_client_profile = {
    ...icp,
    exclusions: [{ kind: 'industry', name: 'Software' }],
  } as typeof icp;
  const { wrapper } = setup();
  await flushPromises();
  await wrapper.get('button[aria-label="Edit ideal clients"]').trigger('click');
  expect(wrapper.get('[role="dialog"] button[type="submit"]').attributes('disabled')).toBeDefined();
  expect(wrapper.get('[role="dialog"]').text()).toContain('Software');
});

it('shows nested ICP validation errors on the ICP fields', async () => {
  const { wrapper } = setup();
  await flushPromises();
  await wrapper.get('button[aria-label="Edit ideal clients"]').trigger('click');
  state.request.mockRejectedValueOnce(
    new ApiError(422, 'validation_error', 'Review the highlighted fields.', [
      {
        path: ['ideal_client_profile', 'industries', 0, 'name'],
        message: 'Choose a collected industry.',
      },
    ]),
  );
  await wrapper.get('[role="dialog"] form').trigger('submit');
  await flushPromises();
  expect(wrapper.get('[aria-current="step"]').text()).toContain('Clients');
  expect(wrapper.text()).toContain('Choose a collected industry.');
});

it('asks before discarding changed dialog fields and guards a browser refresh', async () => {
  const { wrapper } = setup();
  await flushPromises();
  await wrapper.get('button[aria-label="Edit business card"]').trigger('click');
  await wrapper.get('#card-location').setValue('Amsterdam');
  const refresh = new Event('beforeunload', { cancelable: true });
  window.dispatchEvent(refresh);
  expect(refresh.defaultPrevented).toBe(true);
  const confirm = vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true);
  await wrapper.get('.dialog-close').trigger('click');
  await flushPromises();
  expect(wrapper.find('[role="dialog"]').exists()).toBe(true);
  await wrapper.get('button[aria-label="Cancel"]').trigger('click');
  await flushPromises();
  expect(confirm).toHaveBeenCalledTimes(2);
  expect(wrapper.find('[role="dialog"]').exists()).toBe(false);
  expect(wrapper.text()).not.toContain('Amsterdam');
  const cleanRefresh = new Event('beforeunload', { cancelable: true });
  window.dispatchEvent(cleanRefresh);
  expect(cleanRefresh.defaultPrevented).toBe(false);
});

it('leaves Escape on a select to the select, so it never closes the dialog', async () => {
  const { wrapper } = setup();
  await flushPromises();
  await wrapper.get('button[aria-label="Edit ideal clients"]').trigger('click');
  const select = wrapper.get('[role="dialog"] [role="combobox"]');
  await select.trigger('keydown', { code: 'ArrowDown', key: 'ArrowDown' });
  await flushPromises();
  expect(select.attributes('aria-expanded')).toBe('true');
  await select.trigger('keydown', { code: 'Escape', key: 'Escape' });
  // PrimeVue hides its overlay on the next macrotask.
  await new Promise((resolve) => setTimeout(resolve));
  await flushPromises();
  expect(select.attributes('aria-expanded')).toBe('false');
  expect(wrapper.find('[role="dialog"]').exists()).toBe(true);
  await select.trigger('keydown', { code: 'Escape', key: 'Escape' });
  await flushPromises();
  expect(wrapper.find('[role="dialog"]').exists()).toBe(true);
});

it('keeps showing the saved profile after a background refresh fails and offers retry', async () => {
  const { wrapper, client } = setup();
  await flushPromises();
  state.request.mockRejectedValueOnce(new Error('temporary GET failure'));
  await client.refetchQueries({ queryKey: setupKey });
  await flushPromises();
  expect(wrapper.text()).toContain('Fluke Design');
  expect(wrapper.find('button[aria-label="Retry profile"]').exists()).toBe(true);
});

it('keeps the confirmed PUT result when an older profile GET finishes later', async () => {
  const { wrapper, client } = setup();
  await flushPromises();
  let finishGet!: (value: unknown) => void;
  state.request.mockImplementationOnce(() => new Promise((resolve) => (finishGet = resolve)));
  const refresh = client.refetchQueries({ queryKey: setupKey });
  await flushPromises();
  await wrapper.get('button[aria-label="Edit services"]').trigger('click');
  await wrapper.get('#service-description').setValue('Confirmed new service.');
  await wrapper.get('[role="dialog"] form').trigger('submit');
  await flushPromises();
  finishGet(structuredClone(saved));
  await refresh;
  await flushPromises();
  expect(client.getQueryData(setupKey)).toMatchObject({
    service_offering: { description: 'Confirmed new service.' },
  });
  expect(wrapper.text()).toContain('Confirmed new service.');
});

it('does not write the previous identity result after waiting for query cancellation', async () => {
  const { wrapper, client } = setup();
  await flushPromises();
  let finishCancel!: () => void;
  const setData = vi.spyOn(client, 'setQueryData');
  vi.spyOn(client, 'cancelQueries').mockImplementationOnce(
    () => new Promise((resolve) => (finishCancel = resolve)),
  );
  await wrapper.get('button[aria-label="Edit services"]').trigger('click');
  await wrapper.get('#service-description').setValue('Private previous identity edit');
  await wrapper.get('[role="dialog"] form').trigger('submit');
  await flushPromises();
  state.session.value = { account_id: 'account-2', user_id: 'user-2', csrf_token: 'csrf-2' };
  await flushPromises();
  finishCancel();
  await flushPromises();
  expect(setData).not.toHaveBeenCalled();
  expect(wrapper.text()).not.toContain('Private previous identity edit');
});

it('explains an initial configuration conflict without offering a futile retry', async () => {
  state.request.mockRejectedValueOnce(
    new ApiError(409, 'conflict', 'Multiple service offerings exist.'),
  );
  const { wrapper } = setup();
  await flushPromises();
  expect(wrapper.text()).toContain('Multiple service offerings exist.');
  expect(wrapper.text()).toContain('Contact support');
  expect(wrapper.find('button[aria-label="Retry profile"]').exists()).toBe(false);
});

it('leaves the email verification reminder to the app-wide banner', async () => {
  state.security.value = { email_verified: false };
  const { wrapper } = setup();
  await flushPromises();
  expect(wrapper.text()).not.toContain('Verify your email');
});

async function refreshSaved(client: QueryClient): Promise<void> {
  client.setQueryData(setupKey, structuredClone(state.db));
  await flushPromises();
}

it('saves the card without reverting a field another session changed meanwhile', async () => {
  const { wrapper, client } = setup();
  await flushPromises();
  await wrapper.get('button[aria-label="Edit business card"]').trigger('click');
  await wrapper.get('#card-tagline').setValue('Design leadership for B2B SaaS');
  state.db.user.last_name = 'Jones';
  state.db.business.location = 'Leiden, Netherlands';
  await refreshSaved(client);
  await wrapper.get('[role="dialog"] form').trigger('submit');
  await flushPromises();
  expect(writes()).toEqual([
    [
      '/api/v1/me/business',
      { method: 'PATCH', body: { tagline: 'Design leadership for B2B SaaS' } },
    ],
  ]);
});

it('saves matching setup without reverting criteria another session changed meanwhile', async () => {
  const { wrapper, client } = setup();
  await flushPromises();
  await wrapper.get('button[aria-label="Edit services"]').trigger('click');
  await wrapper.get('#service-description').setValue('Research and design.');
  state.db.ideal_client_profile = { ...icp, industries: [{ name: 'Healthcare' }] };
  await refreshSaved(client);
  await wrapper.get('[role="dialog"] form').trigger('submit');
  await flushPromises();
  expect(writes()[0]?.[1].body).toMatchObject({
    service_description: 'Research and design.',
    ideal_client_profile: { industries: [{ name: 'Healthcare' }] },
  });
});

it('takes a business name saved meanwhile instead of blocking on a hidden field', async () => {
  state.db.business.name = null;
  state.db.service_offering = null;
  const { wrapper, client } = setup();
  await flushPromises();
  await wrapper.get('button[aria-label="Edit services"]').trigger('click');
  await wrapper.get('#service-description').setValue('Research.');
  state.db.business.name = 'Fluke Design';
  await refreshSaved(client);
  const dialog = wrapper.get('[role="dialog"]');
  expect(dialog.get('#setup-business-name').element).toHaveProperty('value', 'Fluke Design');
  for (let step = 0; step < 3; step += 1) {
    await dialog.get('form').trigger('submit');
    await flushPromises();
  }
  expect(writes()[0]?.[1].body).toMatchObject({
    business_name: 'Fluke Design',
    service_description: 'Research.',
  });
});

it('leads through every step while setup is incomplete, even with an ICP on record', async () => {
  state.db.service_offering = null;
  const { wrapper } = setup();
  await flushPromises();
  await wrapper.get('button[aria-label="Edit services"]').trigger('click');
  const dialog = wrapper.get('[role="dialog"]');
  expect(dialog.find('button[aria-label="Save"]').exists()).toBe(false);
  await dialog.get('#service-description').setValue('Research.');
  await dialog.get('form').trigger('submit');
  await flushPromises();
  expect(writes()).toHaveLength(0);
  expect(dialog.get('[aria-current="step"]').text()).toContain('Clients');
  expect(dialog.find('button[aria-label="Save"]').exists()).toBe(false);
  await dialog.get('form').trigger('submit');
  await flushPromises();
  expect(dialog.get('[aria-current="step"]').text()).toContain('Exclusions');
  expect(dialog.find('button[aria-label="Save"]').exists()).toBe(true);
});

it.each([
  ['Edit business card', 'Edit business card'],
  ['Edit services', 'Services and ideal clients'],
])('closes the dialog opened by %s on Escape from its header', async (button, header) => {
  const { wrapper } = setup();
  await flushPromises();
  await wrapper.get(`button[aria-label="${button}"]`).trigger('click');
  expect(wrapper.get('[role="dialog"]').attributes('aria-label')).toBe(header);
  await wrapper.get('.dialog-close').trigger('keydown', { code: 'Escape', key: 'Escape' });
  await flushPromises();
  expect(wrapper.find('[role="dialog"]').exists()).toBe(false);
});

it('keeps a confirmed card save in the profile when the refresh after it fails', async () => {
  const { wrapper, client } = setup();
  await flushPromises();
  const respond = state.request.getMockImplementation();
  if (!respond) throw new Error('Expected the API mock');
  state.request.mockImplementation(async (path, options) => {
    if (path === '/api/v1/me/business/setup' && !options?.method)
      throw new ApiError(503, 'unavailable', 'Unavailable', []);
    if (path === '/api/v1/me' && options?.method === 'PATCH')
      throw new ApiError(503, 'unavailable', 'Unavailable', []);
    return respond(path, options);
  });
  await wrapper.get('button[aria-label="Edit business card"]').trigger('click');
  await wrapper.get('#card-tagline').setValue('Design leadership for B2B SaaS');
  await wrapper.get('#card-last-name').setValue('Phillips-Smith');
  await wrapper.get('[role="dialog"] form').trigger('submit');
  await flushPromises();
  const cached = client.getQueryData<typeof saved>(setupKey);
  expect(cached?.business.tagline).toBe('Design leadership for B2B SaaS');
  expect(cached?.user.last_name).toBe('Phillips');
  state.request.mockImplementation(async (path, options) => {
    if (path === '/api/v1/me/business/setup' && !options?.method)
      throw new ApiError(503, 'unavailable', 'Unavailable', []);
    return respond(path, options);
  });
  await wrapper.get('[role="dialog"] form').trigger('submit');
  await flushPromises();
  expect(client.getQueryData<typeof saved>(setupKey)?.user.last_name).toBe('Phillips-Smith');
});

it('keeps the business-name field visible while the user corrects it after a refresh', async () => {
  state.db.business.name = null;
  const { wrapper, client } = setup();
  await flushPromises();
  await wrapper.get('button[aria-label="Edit services"]').trigger('click');
  await wrapper.get('#setup-business-name').setValue('  ');
  state.db.business.name = 'Fluke Design';
  await refreshSaved(client);
  await wrapper.get('#setup-business-name').setValue('F');
  expect(wrapper.find('#setup-business-name').exists()).toBe(true);
});

it('does not send the name change when the session changes after the business save', async () => {
  const { wrapper } = setup();
  await flushPromises();
  const respond = state.request.getMockImplementation();
  if (!respond) throw new Error('Expected the API mock');
  state.request.mockImplementation(async (path, options) => {
    const result = await respond(path, options);
    if (path === '/api/v1/me/business' && options?.method === 'PATCH')
      (state.session as { value: unknown }).value = {
        account_id: 'account-2',
        user_id: 'user-2',
        csrf_token: 'csrf-2',
      };
    return result;
  });
  await wrapper.get('button[aria-label="Edit business card"]').trigger('click');
  await wrapper.get('#card-tagline').setValue('Design leadership for B2B SaaS');
  await wrapper.get('#card-last-name').setValue('Phillips-Smith');
  await wrapper.get('[role="dialog"] form').trigger('submit');
  await flushPromises();
  expect(writes().map(([path]) => path)).toEqual(['/api/v1/me/business']);
});

it('explains a conflict that disables Save on the Services step', async () => {
  const { wrapper, client } = setup();
  await flushPromises();
  await wrapper.get('button[aria-label="Edit services"]').trigger('click');
  await flushPromises();
  state.db.ideal_client_profile = {
    ...icp,
    exclusions: [{ kind: 'industry', name: 'Software' }],
  };
  await refreshSaved(client);
  const dialog = wrapper.get('[role="dialog"]');
  expect(dialog.find('#service-description').exists()).toBe(true);
  expect(dialog.get('button[aria-label="Save"]').attributes('disabled')).toBeDefined();
  expect(dialog.text()).toContain('Software is both selected and excluded.');
});
