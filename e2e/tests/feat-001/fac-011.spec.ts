import { expect, test } from '@playwright/test';
import { accounts, expectTaskHidden, expectTaskVisible, openDashboardAs } from '../../support/helpers';

test('Status filters and title search combine predictably', { tag: ['@FEAT-001', '@FAC-011'] }, async ({
  page,
}) => {
  await test.step('Given a signed-in staff member has Pending and Completed tasks', async () => {
    await openDashboardAs(page, accounts.primary);
    await expectTaskVisible(page, 'Restock supplies');
    await expectTaskVisible(page, 'Close register');
  });

  await test.step('When the staff member selects All', async () => {
    await page.getByRole('button', { name: 'All' }).click();
  });

  await test.step('Then both Pending and Completed tasks are shown', async () => {
    await expectTaskVisible(page, 'Restock supplies');
    await expectTaskVisible(page, 'Close register');
  });

  await test.step('When the staff member selects Pending', async () => {
    await page.getByRole('button', { name: 'Pending' }).click();
  });

  await test.step('Then only Pending tasks are shown', async () => {
    await expectTaskVisible(page, 'Restock supplies');
    await expectTaskHidden(page, 'Close register');
  });

  await test.step('When the staff member selects Completed', async () => {
    await page.getByRole('button', { name: 'Completed' }).click();
  });

  await test.step('Then only Completed tasks are shown', async () => {
    await expectTaskVisible(page, 'Close register');
    await expectTaskHidden(page, 'Restock supplies');
  });

  await test.step('When the staff member selects All and searches for STOCK', async () => {
    await page.getByRole('button', { name: 'All' }).click();
    await page.getByLabel('Search tasks').fill('STOCK');
  });

  await test.step('Then Restock supplies is shown', async () => {
    await expectTaskVisible(page, 'Restock supplies');
  });

  await test.step('And the task with stock only in its description is not shown', async () => {
    await expectTaskHidden(page, 'Audit pantry labels');
  });

  await test.step('When the staff member selects Completed while searching for STOCK', async () => {
    await page.getByRole('button', { name: 'Completed' }).click();
  });

  await test.step('Then the matching Pending task is not shown', async () => {
    await expectTaskHidden(page, 'Restock supplies');
  });

  await test.step('When the staff member searches for a title that no task has', async () => {
    await page.getByLabel('Search tasks').fill('not a real task title');
  });

  await test.step('Then No matching tasks is shown', async () => {
    await expect(page.getByRole('heading', { name: 'No matching tasks' })).toBeVisible();
  });

  await test.step('When the staff member clears the search', async () => {
    await page.getByRole('button', { name: 'Clear' }).click();
  });

  await test.step("Then the results allowed by the selected status filter return", async () => {
    await expectTaskVisible(page, 'Close register');
    await expectTaskHidden(page, 'Restock supplies');
  });
});
