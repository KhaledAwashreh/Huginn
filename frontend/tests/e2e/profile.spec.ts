import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

test('the profile reads as a page and each section saves through its own dialog', async ({
  page,
}) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill('browser-bob@example.test');
  await page.getByLabel('Password', { exact: true }).fill('browser-only-correct-horse-battery');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Recommendations', exact: true })).toBeVisible();
  const verifyBanner = page.getByRole('region', { name: 'Email verification', exact: true });
  await expect(verifyBanner).toContainText('Verify your email in Security');
  await verifyBanner.getByRole('button', { name: 'Open Security', exact: true }).click();
  await expect(page.getByRole('dialog', { name: 'Security', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Close settings', exact: true }).click();
  await page.getByRole('link', { name: 'Profile', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Profile', exact: true })).toBeVisible();
  await expect(verifyBanner).toBeVisible();
  const card = page.getByRole('region', { name: 'Business card', exact: true });
  const services = page.getByRole('region', { name: 'Services', exact: true });
  const clients = page.getByRole('region', { name: 'Ideal clients', exact: true });
  await expect(card).toBeVisible();
  await expect(page.getByRole('textbox')).toHaveCount(0);
  await expect(page.getByText('browser-bob@example.test')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Save profile' })).toHaveCount(0);
  const personalBefore = await (await page.request.get('/api/v1/me/professional-profile')).json();

  await page.getByRole('button', { name: 'Edit business card', exact: true }).click();
  const cardDialog = page.getByRole('dialog', { name: 'Edit business card', exact: true });
  await cardDialog.getByLabel('First name (required)').fill('Bob');
  await cardDialog.getByLabel('Last name (required)').fill('Browser');
  await cardDialog.getByLabel('Business name (required)').fill('Early-stage product studio');
  await cardDialog.getByLabel('Title or tagline').fill('Product design for small teams');
  await cardDialog.getByLabel('Location').fill('Haarlem, Netherlands');
  await cardDialog.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(cardDialog).toHaveCount(0);
  await expect(page.getByRole('status').filter({ hasText: 'Business card saved.' })).toBeVisible();
  await expect(card.getByRole('heading', { name: 'Bob Browser', exact: true })).toBeVisible();
  for (const text of [
    'Early-stage product studio',
    'Product design for small teams',
    'Haarlem, Netherlands',
  ])
    await expect(card).toContainText(text);
  const business = await (await page.request.get('/api/v1/me/business')).json();
  expect(business).toMatchObject({
    name: 'Early-stage product studio',
    tagline: 'Product design for small teams',
    location: 'Haarlem, Netherlands',
  });

  await page.getByRole('button', { name: 'Edit services', exact: true }).click();
  const setupDialog = page.getByRole('dialog', { name: 'Set up matching', exact: true });
  await expect(setupDialog.getByRole('button', { name: 'Save', exact: true })).toHaveCount(0);
  await setupDialog
    .getByLabel('Services', { exact: true })
    .fill('Research and product design for small teams.');
  await setupDialog.getByRole('button', { name: 'Next', exact: true }).click();
  await expect(setupDialog.getByLabel('Services', { exact: true })).toHaveCount(0);
  await expect(setupDialog.getByRole('heading', { name: 'Clients', exact: true })).toBeVisible();
  await expect(setupDialog.getByLabel('Name (required)', { exact: true })).toHaveCount(0);
  await setupDialog
    .getByRole('combobox', { name: 'Collected industry options' })
    .press('ArrowDown');
  await page.getByRole('option', { name: /^Healthcare ·/ }).click();
  await setupDialog.getByRole('combobox', { name: 'Collected industry options' }).press('Escape');
  await expect(page.getByRole('listbox')).toHaveCount(0);
  await setupDialog.getByRole('button', { name: '11-100', exact: true }).click();
  const clientLabelWeights = await setupDialog
    .locator('legend')
    .evaluateAll((items) => items.map((item) => getComputedStyle(item).fontWeight));
  const dialogBox = await setupDialog.boundingBox();
  await setupDialog.getByRole('button', { name: 'Next', exact: true }).click();
  await expect(setupDialog.getByRole('heading', { name: 'Exclusions', exact: true })).toBeVisible();
  // The fixed size fits the tallest step, so no step ends in a large empty band.
  const unusedHeight = await setupDialog.locator('.step-body').evaluate((body) => {
    const contentBottom = Math.max(
      ...[...body.children].map((child) => child.getBoundingClientRect().bottom),
    );
    return body.getBoundingClientRect().bottom - contentBottom;
  });
  expect(unusedHeight).toBeGreaterThanOrEqual(0);
  expect(unusedHeight).toBeLessThan(48);
  const exclusionLabelWeight = await setupDialog
    .getByRole('heading', { name: 'Industries', exact: true })
    .evaluate((item) => getComputedStyle(item).fontWeight);
  expect(clientLabelWeights).toEqual([
    exclusionLabelWeight,
    exclusionLabelWeight,
    exclusionLabelWeight,
  ]);
  expect(await setupDialog.boundingBox()).toEqual(dialogBox);
  const saving = page.waitForResponse(
    (response) =>
      response.request().method() === 'PUT' && response.url().endsWith('/api/v1/me/business/setup'),
  );
  await setupDialog.getByRole('button', { name: 'Save', exact: true }).click();
  const savedProfile = await saving;
  expect(savedProfile.status()).toBe(200);
  expect(savedProfile.request().postDataJSON()).not.toHaveProperty('email');
  await expect(setupDialog).toHaveCount(0);
  await expect(page.getByRole('status').filter({ hasText: 'Services saved.' })).toBeVisible();
  await expect(services).toContainText('Research and product design for small teams.');
  await expect(clients).toContainText('Healthcare');
  await expect(clients).toContainText('11-100 employees');
  const first = await (await page.request.get('/api/v1/me/business/setup')).json();
  expect(first.business.name).toBe('Early-stage product studio');
  expect(first.service_offering.description).toBe('Research and product design for small teams.');
  expect(first.ideal_client_profile.name).toBe('Ideal clients');
  expect(first.ideal_client_profile.company_sizes).toEqual([{ band: '11-100' }]);
  const beforeStrategies = (
    await (await page.request.get('/api/v1/discovery-strategies?limit=100')).json()
  ).items;
  expect(beforeStrategies).toHaveLength(1);
  expect(beforeStrategies[0]).toMatchObject({
    is_active: true,
    service_offering_id: first.service_offering.id,
    ideal_client_profile_id: first.ideal_client_profile.id,
  });
  expect(await (await page.request.get('/api/v1/me/professional-profile')).json()).toEqual(
    personalBefore,
  );

  await page.getByRole('button', { name: 'Edit ideal clients', exact: true }).click();
  const icpDialog = page.getByRole('dialog', { name: 'Services and ideal clients', exact: true });
  await expect(icpDialog.getByLabel('Services', { exact: true })).toHaveCount(0);
  await icpDialog.getByRole('combobox', { name: 'Collected industry options' }).press('ArrowDown');
  await page.getByRole('option', { name: /^Fintech ·/ }).click();
  await icpDialog.getByRole('combobox', { name: 'Collected industry options' }).press('Escape');
  await expect(page.getByRole('listbox')).toHaveCount(0);
  page.once('dialog', (prompt) => void prompt.accept());
  await icpDialog.getByRole('button', { name: 'Cancel', exact: true }).click();
  await expect(icpDialog).toHaveCount(0);
  await expect(clients).not.toContainText('Fintech');
  await page.getByRole('button', { name: 'Edit ideal clients', exact: true }).click();
  await icpDialog.getByRole('combobox', { name: 'Collected industry options' }).press('ArrowDown');
  await page.getByRole('option', { name: /^Fintech ·/ }).click();
  await icpDialog.getByRole('combobox', { name: 'Collected industry options' }).press('Escape');
  await expect(page.getByRole('listbox')).toHaveCount(0);
  await icpDialog.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(icpDialog).toHaveCount(0);
  await expect(page.getByRole('status').filter({ hasText: 'Ideal clients saved.' })).toBeVisible();

  await page.getByRole('button', { name: 'Edit services', exact: true }).click();
  const servicesDialog = page.getByRole('dialog', {
    name: 'Services and ideal clients',
    exact: true,
  });
  await expect(
    servicesDialog.getByRole('combobox', { name: 'Collected industry options' }),
  ).toHaveCount(0);
  await servicesDialog
    .getByLabel('Services', { exact: true })
    .fill('Product strategy and design for engineering teams.');
  await servicesDialog.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(servicesDialog).toHaveCount(0);
  await page.reload();
  await expect(services).toContainText('Product strategy and design for engineering teams.');
  await expect(clients).toContainText('Fintech');
  const after = await (await page.request.get('/api/v1/me/business/setup')).json();
  expect(after.service_offering.id).toBe(first.service_offering.id);
  expect(after.ideal_client_profile.id).toBe(first.ideal_client_profile.id);
  expect(after.ideal_client_profile.industries).toEqual([
    { name: 'Healthcare' },
    { name: 'Fintech' },
  ]);
  const afterStrategies = (
    await (await page.request.get('/api/v1/discovery-strategies?limit=100')).json()
  ).items;
  expect(afterStrategies.map((item: { id: string }) => item.id)).toEqual(
    beforeStrategies.map((item: { id: string }) => item.id),
  );
  for (const width of [1280, 375]) {
    await page.setViewportSize({ width, height: 900 });
    await expect
      .poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
      .toBe(true);
    await page.screenshot({ path: `test-results/profile-${width}.png`, fullPage: true });
  }
  await page.setViewportSize({ width: 1280, height: 900 });
  await services.hover();
  await page.screenshot({ path: 'test-results/profile-hover.png', fullPage: true });
  // Scan at rest: a half-faded hover chip is not a state anyone reads.
  await page.mouse.move(0, 0);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  expect(
    (
      await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa'])
        .analyze()
    ).violations,
  ).toEqual([]);
  await page.getByRole('button', { name: 'Edit business card', exact: true }).click();
  await page.screenshot({ path: 'test-results/profile-card-dialog.png', fullPage: false });
  expect(
    (
      await new AxeBuilder({ page })
        .include('.p-dialog')
        .withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa'])
        .analyze()
    ).violations,
  ).toEqual([]);
  // Escape from the header close button takes the same guarded close as the form.
  await cardDialog.getByRole('button', { name: 'Close', exact: true }).focus();
  await page.keyboard.press('Escape');
  await expect(cardDialog).toHaveCount(0);
  await page.getByRole('button', { name: 'Bob Browser', exact: true }).click();
  await expect(
    page.locator('.user-menu-popup').getByRole('menuitem', { name: 'Profile', exact: true }),
  ).toHaveCount(0);
  await page.getByRole('menuitem', { name: 'Settings', exact: true }).click();
  await expect(page.getByRole('dialog', { name: 'Account', exact: true })).toBeVisible();
  expect(errors).toEqual([]);
});

test('a Services save preserves a confirmed Account name after a failed profile refresh', async ({
  page,
}) => {
  await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill('browser-config@example.test');
  await page.getByLabel('Password', { exact: true }).fill('browser-only-correct-horse-battery');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  const profileLink = page.getByRole('link', { name: 'Profile', exact: true });
  await expect(profileLink).toBeVisible();
  const session = await (await page.request.get('/api/v1/sessions/current')).json();
  const seed = await page.request.put('/api/v1/me/business/setup', {
    headers: { 'X-CSRF-Token': session.csrf_token },
    data: {
      business_name: 'Design studio',
      your_name: 'Bob Browser',
      service_description: 'Initial service description.',
      ideal_client_profile: { name: 'Ideal clients' },
    },
  });
  expect(seed.status()).toBe(200);
  const baseline = await seed.json();
  const strategiesPath = '/api/v1/discovery-strategies?limit=100';
  const strategies = (await (await page.request.get(strategiesPath)).json()).items;

  await page.goto('/profile');
  await expect(page.getByRole('heading', { name: 'Bob Browser', exact: true })).toBeVisible();
  await page.route('**/api/v1/me/business/setup', async (route) => {
    if (route.request().method() === 'GET') await route.fulfill({ status: 503, json: {} });
    else await route.continue();
  });
  await page.getByRole('button', { name: 'Bob Browser', exact: true }).click();
  await page.getByRole('menuitem', { name: 'Settings', exact: true }).click();
  const account = page.getByRole('dialog', { name: 'Account', exact: true });
  await account.getByLabel('First name', { exact: true }).fill('Robert');
  await account.getByRole('button', { name: 'Save changes', exact: true }).click();
  await expect(page.getByText('Your profile could not be refreshed.')).toBeVisible();
  await expect(account.getByLabel('First name', { exact: true })).toBeEnabled();
  await account.getByRole('button', { name: 'Close settings', exact: true }).click();
  await expect(account).toHaveCount(0);
  const confirmedUser = await (await page.request.get('/api/v1/me')).json();
  expect(confirmedUser.first_name).toBe('Robert');

  await page.getByRole('button', { name: 'Edit services', exact: true }).click();
  const services = page.getByRole('dialog', { name: 'Services and ideal clients', exact: true });
  await services.getByLabel('Services', { exact: true }).fill('Updated service description.');
  await services.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(services).toHaveCount(0);
  const after = await (await page.request.get('/api/v1/me/business/setup')).json();
  expect(after.service_offering.id).toBe(baseline.service_offering.id);
  expect(after.service_offering.description).toBe('Updated service description.');
  expect(after.user).toEqual(confirmedUser);
  expect(after.business).toEqual(baseline.business);
  expect(after.ideal_client_profile).toEqual(baseline.ideal_client_profile);
  expect((await (await page.request.get(strategiesPath)).json()).items).toEqual(strategies);
});
