import { expect, test } from '@playwright/test';

test.beforeEach(async ({ request }) => {
  const reset = await request.post(
    `http://127.0.0.1:${process.env.HUGINN_BROWSER_API_PORT ?? '8000'}/__fixture__/reset-icp-conflicts`,
  );
  expect(reset.ok()).toBe(true);
});

test('legacy ICP overlaps are visible and removable and new overlaps are disabled', async ({
  page,
}) => {
  await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill('browser-icp-conflicts@example.test');
  await page.getByLabel('Password', { exact: true }).fill('browser-only-correct-horse-battery');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Recommendations', exact: true })).toBeVisible();
  const browserPrompts: string[] = [];
  page.on('dialog', (prompt) => {
    browserPrompts.push(prompt.message());
    void prompt.dismiss();
  });
  await page.goto('/profile');
  await page.getByRole('button', { name: 'Edit ideal clients', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Set up matching', exact: true });
  await expect(dialog).toBeVisible();
  await expect(
    page.getByText('Analytics is both selected and excluded.', { exact: false }),
  ).toBeVisible();
  await expect(
    page.getByText('United States is both selected and excluded.', { exact: false }),
  ).toBeVisible();
  // Setup is incomplete, so Save waits for the last step.
  await expect(dialog.getByRole('button', { name: 'Save', exact: true })).toHaveCount(0);
  const industries = page.getByRole('combobox', {
    name: 'Collected industry options',
    exact: true,
  });
  await industries.focus();
  await industries.press('ArrowDown');
  const selectedIndustry = page.getByRole('option', { name: /^Analytics ·/ });
  await expect(selectedIndustry).toHaveAttribute('aria-selected', 'true');
  await industries.press('Space');
  await expect(selectedIndustry).toHaveAttribute('aria-selected', 'false');
  await industries.press('Escape');
  await expect(
    page.getByText('Analytics is both selected and excluded.', { exact: false }),
  ).toHaveCount(0);
  await industries.focus();
  await industries.press('ArrowDown');
  await expect(page.getByRole('option', { name: /^Analytics ·/ })).toHaveAttribute(
    'aria-disabled',
    'true',
  );
  await industries.press('Escape');
  const countries = page.getByRole('combobox', { name: 'Collected countries', exact: true });
  await countries.focus();
  await countries.press('ArrowDown');
  const selectedCountry = page.getByRole('option', { name: /^USA ·/ });
  await expect(selectedCountry).toHaveAttribute('aria-selected', 'true');
  await countries.press('Space');
  await expect(selectedCountry).toHaveAttribute('aria-selected', 'false');
  await countries.press('Escape');
  await expect(page.getByText('both selected and excluded', { exact: false })).toHaveCount(0);
  await countries.focus();
  await countries.press('ArrowDown');
  await expect(page.getByRole('option', { name: /^USA ·/ })).toHaveAttribute(
    'aria-disabled',
    'true',
  );
  await expect(page.getByRole('option', { name: /^United States ·/ })).toHaveAttribute(
    'aria-disabled',
    'true',
  );
  await countries.press('Escape');
  // The button is also disabled while saving, so wait for the save itself before reading it back.
  const selectedProfileId = '00000000-0000-0000-0000-000000000333';
  await dialog.getByRole('button', { name: 'Back', exact: true }).click();
  await dialog.getByLabel('Business name', { exact: true }).fill('Conflict repair business');
  await dialog
    .getByLabel('Services', { exact: true })
    .fill('Software engineering for analytics teams.');
  await dialog.getByRole('button', { name: 'Next', exact: true }).click();
  await dialog.getByRole('button', { name: 'Next', exact: true }).click();
  const saveResponse = page.waitForResponse(
    (response) =>
      response.request().method() === 'PUT' && response.url().endsWith('/me/business/setup'),
  );
  await dialog.getByRole('button', { name: 'Save', exact: true }).click();
  expect((await saveResponse).status()).toBe(200);
  await expect(dialog).toHaveCount(0);
  const saved = await page.request.get(`/api/v1/ideal-client-profiles/${selectedProfileId}`);
  expect(saved.status()).toBe(200);
  const value = await saved.json();
  expect(value.industries).toEqual([]);
  expect(value.geographies).toEqual([]);
  expect(value.exclusions).toHaveLength(2);
  // Closing a dropdown with Escape must not try to close the modal around it.
  expect(browserPrompts).toEqual([]);
  await page.getByRole('button', { name: 'Edit ideal clients', exact: true }).click();
  await expect(
    page.getByRole('dialog', { name: 'Services and ideal clients', exact: true }),
  ).toBeVisible();
});
