import { expect, test } from '@playwright/test';
import { accounts, expectTaskHidden, expectTaskVisible, openAddTaskDialog, signInViaPreview } from '../../support/helpers';

test('A saved task follows the same staff member to another device', { tag: ['@FEAT-001', '@FAC-004'] }, async ({
  browser,
  page,
}) => {
  await test.step('Given an invited staff member is signed in on a work laptop', async () => {
    await signInViaPreview(page, accounts.primary);
  });

  await test.step('When the staff member saves a task named Prepare opening checklist', async () => {
    await openAddTaskDialog(page);
    await page.getByLabel('Title').fill('Prepare opening checklist');
    await page.getByRole('button', { name: 'Save task' }).click();
    await expectTaskVisible(page, 'Prepare opening checklist');
  });

  const phoneContext = await browser.newContext({
    viewport: { width: 390, height: 844 },
  });
  const phonePage = await phoneContext.newPage();

  await test.step('And the same staff member opens the tracker welcome screen on a phone', async () => {
    await phonePage.goto('/');
    await expect(phonePage.getByRole('heading', { name: 'Welcome to To-Do List Tracker' })).toBeVisible();
  });

  await test.step('And the staff member signs in through the managed provider', async () => {
    await signInViaPreview(phonePage, accounts.primary);
  });

  await test.step('Then the private dashboard on the phone shows Prepare opening checklist', async () => {
    await expectTaskVisible(phonePage, 'Prepare opening checklist');
  });

  await test.step("And no other staff member's tasks are shown", async () => {
    await expectTaskHidden(phonePage, 'Secondary private note');
  });

  await phoneContext.close();
});
