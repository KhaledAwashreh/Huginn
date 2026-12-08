import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';

const PASSWORD = 'browser-only-correct-horse-battery';
async function login(page: Page, email: string): Promise<void> {
  await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill(email);
  await page.getByLabel('Password', { exact: true }).fill(PASSWORD);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Recommendations', exact: true })).toBeVisible();
}
async function openSecurity(page: Page): Promise<void> {
  await page.locator('.user-menu-trigger').click();
  await page.getByRole('menuitem', { name: 'Settings', exact: true }).click();
  await page
    .getByRole('navigation', { name: 'Settings sections' })
    .getByRole('button', { name: 'Security', exact: true })
    .click();
}

test('the user menu leads to Settings, which opens at the account email', async ({ page }) => {
  await login(page, 'browser-config@example.test');
  await page.locator('.user-menu-trigger').click();
  const menu = page.locator('.user-menu-popup');
  await expect(menu.locator('.identity')).toContainText('browser-config@example.test');
  await expect(menu.getByRole('menuitem')).toHaveCount(3);
  expect(
    await menu.getByRole('menuitem').evaluateAll((items) => items.map((item) => item.ariaLabel)),
  ).toEqual(['Settings', 'Dark mode', 'Sign out']);
  const darkMode = menu.getByRole('menuitem', { name: 'Dark mode', exact: true });
  await expect(darkMode).toHaveAttribute('aria-disabled', 'true');
  await expect(darkMode.getByText('Coming soon', { exact: true })).toBeVisible();
  await expect(darkMode).toHaveAttribute('aria-description', 'Coming soon');
  await expect(menu.getByRole('menuitem', { name: 'Settings', exact: true })).not.toHaveAttribute(
    'aria-description',
  );
  await menu.getByRole('menuitem', { name: 'Settings', exact: true }).click();
  const settings = page.getByRole('dialog', { name: 'Account', exact: true });
  await expect(settings.getByLabel('Login email', { exact: true })).toHaveValue(
    'browser-config@example.test',
  );
});

test('legacy configuration links lead to the profile page', async ({ page }) => {
  await login(page, 'browser-config@example.test');
  for (const path of [
    '/account',
    '/professional-profile',
    '/offerings',
    '/offerings/new',
    '/strategies',
    '/strategies/new',
  ]) {
    await page.goto(path);
    await expect(page).toHaveURL(/\/profile$/);
    await expect(page.getByRole('heading', { name: 'Profile', exact: true })).toBeVisible();
    await expect(
      page.getByRole('button', { name: 'Edit business card', exact: true }),
    ).toBeVisible();
  }
  await expect(page.getByRole('combobox', { name: 'Discovery strategy', exact: true })).toHaveCount(
    0,
  );
});

test('password change in Security revokes all browser sessions', async ({
  page,
  browser,
  baseURL,
}) => {
  await login(page, 'browser-password@example.test');
  const other = await browser.newContext(baseURL ? { baseURL } : {});
  const otherPage = await other.newPage();
  await login(otherPage, 'browser-password@example.test');
  await openSecurity(page);
  await page.getByLabel('Current password', { exact: true }).fill(PASSWORD);
  await page
    .getByLabel('New password', { exact: true })
    .fill('changed-browser-password-with-no-creation-complexity');
  await page.getByRole('button', { name: 'Change password', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Welcome back' })).toBeVisible();
  expect((await otherPage.request.get('/api/v1/sessions/current')).status()).toBe(401);
  await other.close();
});

test('Security settings retain keyboard access and narrow layout', async ({ page }) => {
  await login(page, 'browser-visual@example.test');
  await openSecurity(page);
  await page.getByLabel('Current password', { exact: true }).focus();
  await page.keyboard.press('Tab');
  await expect(page.getByLabel('New password', { exact: true })).toBeFocused();
  await page.waitForFunction(() =>
    document.getAnimations().every((animation) => animation.playState !== 'running'),
  );
  expect(
    (
      await new AxeBuilder({ page })
        .include('.settings-dialog')
        .withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa'])
        .analyze()
    ).violations,
  ).toEqual([]);
  await page.setViewportSize({ width: 320, height: 900 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true,
  );
  await expect(page.getByRole('button', { name: 'Close settings' })).toBeVisible();
  await page.screenshot({ path: 'test-results/settings-security-narrow.png', fullPage: true });
});

test('Security connects Google only after an explicit action', async ({ page }) => {
  let linked = false;
  let linkRequests = 0;
  await page.route('**/api/v1/auth/google', (route) =>
    route.fulfill({ json: { enabled: true, linked } }),
  );
  await page.goto('/login');
  const googleSignIn = page.getByRole('link', { name: 'Sign in with Google', exact: true });
  await expect(googleSignIn).toHaveAttribute('href', '/api/v1/auth/google/start');
  await expect(googleSignIn.getByRole('img')).toHaveJSProperty('naturalWidth', 360);
  await googleSignIn.focus();
  await expect(googleSignIn).toBeFocused();
  await login(page, 'browser-visual@example.test');
  const session = await (await page.request.get('/api/v1/sessions/current')).json();
  await page.route('**/api/v1/auth/google/link', async (route) => {
    linkRequests++;
    expect(route.request().method()).toBe('POST');
    expect(route.request().headers()['x-csrf-token']).toBe(session.csrf_token);
    linked = true;
    await route.fulfill({
      json: { authorization_url: new URL('/profile?google=linked', page.url()).href },
    });
  });
  await openSecurity(page);
  const connect = page.getByRole('button', { name: 'Connect Google', exact: true });
  await expect(connect).toBeVisible();
  expect(linkRequests).toBe(0);
  await connect.click();
  await expect(page.getByRole('status').filter({ hasText: 'Google connected.' })).toBeVisible();
  expect(linkRequests).toBe(1);
  await openSecurity(page);
  await expect(page.getByText('Google is connected to your account.')).toBeVisible();
  await expect(connect).toHaveCount(0);
});
