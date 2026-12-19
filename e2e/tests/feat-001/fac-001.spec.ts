import { expect, test } from '@playwright/test';

test('Signed-out visitors see welcome from tracker entry points', { tag: ['@FEAT-001', '@FAC-001'] }, async ({
  page,
}) => {
  let providerRequests = 0;

  await test.step('Given a signed-out visitor opens the tracker entry page', async () => {
    await page.route('**/auth/login**', (route) => {
      providerRequests += 1;
      return route.continue();
    });
    await page.goto('/');
  });

  await test.step('Then the welcome screen shows Sign in', async () => {
    await expect(page.getByRole('heading', { name: 'Welcome to To-Do List Tracker' })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Sign in' })).toBeVisible();
  });

  await test.step('And no private task data is shown', async () => {
    await expect(page.getByRole('heading', { name: 'Task dashboard' })).toHaveCount(0);
    await expect(page.getByRole('heading', { name: 'My tasks' })).toHaveCount(0);
    await expect(page.getByText('Restock supplies')).toHaveCount(0);
  });

  await test.step('And the managed provider is not opened automatically', async () => {
    expect(providerRequests).toBe(0);
    await expect(page).toHaveURL('/');
  });

  await test.step('When the signed-out visitor opens a saved dashboard bookmark', async () => {
    await page.goto('/dashboard');
  });

  await test.step('Then the welcome screen still shows Sign in', async () => {
    await expect(page.getByRole('heading', { name: 'Welcome to To-Do List Tracker' })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Sign in' })).toBeVisible();
  });

  await test.step('And no private task data is shown', async () => {
    await expect(page.getByRole('heading', { name: 'Task dashboard' })).toHaveCount(0);
    await expect(page.getByText('Restock supplies')).toHaveCount(0);
  });

  await test.step('And the managed provider is not opened automatically', async () => {
    expect(providerRequests).toBe(0);
    await expect(page).toHaveURL('/dashboard');
  });
});
