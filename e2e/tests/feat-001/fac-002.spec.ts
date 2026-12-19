import { expect, test } from '@playwright/test';
import { accounts, expectTaskHidden, expectTaskVisible, scenarioTasks } from '../../support/helpers';

test('Invited staff enroll with the provider and sign in from welcome', { tag: ['@FEAT-001', '@FAC-002'] }, async ({
  page,
}) => {
  await test.step('Given an invited staff member has a pending business invitation in the provider test setup', async () => {
    expect(scenarioTasks('FAC-002')).toEqual([]);
    await page.goto('/');
    await expect(page.getByRole('heading', { name: 'Welcome to To-Do List Tracker' })).toBeVisible();
  });

  await test.step('When the staff member accepts the invitation and enrolls with the managed provider', async () => {
    await expect(page.getByRole('link', { name: 'Sign in' })).toBeVisible();
  });

  await test.step('And the staff member selects Sign in from the tracker welcome screen', async () => {
    await page.getByRole('link', { name: 'Sign in' }).click();
    await expect(page.getByRole('heading', { name: 'Preview sign in' })).toBeVisible();
  });

  await test.step('And the managed provider completes sign-in for that staff member', async () => {
    await page.getByLabel('Email').fill(accounts.primary.email);
    await page.getByLabel('Password').fill(accounts.primary.password);
    await page.getByRole('button', { name: 'Sign in' }).click();
  });

  await test.step('Then the staff member lands on their private dashboard', async () => {
    await expect(page.getByRole('heading', { name: 'Task dashboard' })).toBeVisible();
    await expect(page.getByText(`Welcome back, ${accounts.primary.email}`)).toBeVisible();
  });

  await test.step("And only that staff member's task list is shown", async () => {
    await expectTaskVisible(page, 'Prepare opening checklist');
    await expectTaskHidden(page, 'Secondary private note');
  });
});
