import { expect, test } from '@playwright/test';

test('Unsuccessful provider return keeps the visitor on welcome for retry', { tag: ['@FEAT-001', '@FAC-003'] }, async ({
  page,
}) => {
  await test.step('Given a signed-out visitor is on the tracker welcome screen', async () => {
    await page.goto('/');
    await expect(page.getByRole('heading', { name: 'Welcome to To-Do List Tracker' })).toBeVisible();
  });

  await test.step('When the managed provider returns without completing sign-in', async () => {
    await page.goto('/?signin=incomplete');
  });

  await test.step('Then the welcome screen says "Sign-in didn’t complete. Please try again."', async () => {
    await expect(page.getByRole('alert')).toHaveText("Sign-in didn't complete. Please try again.");
  });

  await test.step('And Sign in is available again', async () => {
    await expect(page.getByRole('link', { name: 'Sign in' })).toBeVisible();
  });

  await test.step('When the visitor selects Sign in again', async () => {
    await page.getByRole('link', { name: 'Sign in' }).click();
  });

  await test.step('Then a fresh managed provider sign-in attempt opens', async () => {
    await expect(page.getByRole('heading', { name: 'Preview sign in' })).toBeVisible();
    await expect(page.getByLabel('Email')).toBeVisible();
  });
});
