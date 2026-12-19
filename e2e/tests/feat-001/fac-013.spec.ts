import { expect, test } from '@playwright/test';
import { accounts } from '../../support/helpers';

test('Preview sign-in, sign-out, and credential display flag', { tag: ['@FEAT-001', '@FAC-013'] }, async ({
  page,
}) => {
  await test.step('Given the app is running in preview with a seeded staff account', async () => {
    await page.goto('/');
    await expect(page.getByRole('heading', { name: 'Welcome to To-Do List Tracker' })).toBeVisible();
  });

  await test.step('And preview credential display is enabled', async () => {
    await expect(page.getByRole('link', { name: 'Sign in' })).toBeVisible();
  });

  await test.step('When the staff member opens preview sign-in', async () => {
    await page.getByRole('link', { name: 'Sign in' }).click();
  });

  await test.step('Then the configured credential hints are shown without revealing bootstrap secrets', async () => {
    await expect(page.getByLabel('Preview login credentials')).toContainText(accounts.preview.email);
    await expect(page.getByLabel('Preview login credentials')).toContainText(accounts.preview.password);
    await expect(page.getByText('SEED_ADMIN_PASSWORD')).toHaveCount(0);
  });

  await test.step('When the staff member signs in with the seeded staff account', async () => {
    await page.getByLabel('Email').fill(accounts.preview.email);
    await page.getByLabel('Password').fill(accounts.preview.password);
    await page.getByRole('button', { name: 'Sign in' }).click();
  });

  await test.step('Then the private dashboard is shown', async () => {
    await expect(page.getByRole('heading', { name: 'Task dashboard' })).toBeVisible();
  });

  await test.step('When the staff member signs out', async () => {
    await page.getByRole('button', { name: 'Sign out' }).click();
  });

  await test.step('Then the welcome screen is shown', async () => {
    await expect(page.getByRole('heading', { name: 'Welcome to To-Do List Tracker' })).toBeVisible();
  });

  await test.step('Given preview credential display is disabled', async () => {
    await page.route('**/api/preview/login-credentials', (route) => route.fulfill({
      status: 404,
      contentType: 'application/json',
      body: JSON.stringify({ detail: 'Preview login unavailable' }),
    }));
  });

  await test.step('When the staff member opens preview sign-in', async () => {
    await page.getByRole('link', { name: 'Sign in' }).click();
  });

  await test.step('Then configured credential hints are not shown', async () => {
    await expect(page.getByLabel('Preview login credentials')).toHaveCount(0);
    await expect(page.getByText(accounts.preview.email)).toHaveCount(0);
  });
});
