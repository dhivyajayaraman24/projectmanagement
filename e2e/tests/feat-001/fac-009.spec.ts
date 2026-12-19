import { expect, test } from '@playwright/test';
import { accounts, expectCounts, expectTaskHidden, expectTaskVisible, openDashboardAs, scenarioTasks } from '../../support/helpers';

test('Deletion requires confirmation and stays deleted after reload', { tag: ['@FEAT-001', '@FAC-009'] }, async ({
  page,
}) => {
  const [deletableTask] = scenarioTasks('FAC-009');

  await test.step('Given a signed-in staff member has a task ready for deletion', async () => {
    await openDashboardAs(page, accounts.primary);
    await expectTaskVisible(page, deletableTask);
    await expectCounts(page, { total: 1, pending: 1, completed: 0 });
  });

  await test.step('When the staff member starts deleting the task', async () => {
    await page.getByRole('button', { name: `Delete ${deletableTask.title}` }).click();
    await expect(page.getByRole('dialog', { name: 'Delete task?' })).toBeVisible();
  });

  await test.step('And the staff member cancels deletion', async () => {
    await page.getByRole('button', { name: 'Cancel' }).click();
  });

  await test.step('Then the task remains in the list', async () => {
    await expectTaskVisible(page, deletableTask);
  });

  await test.step('And the task counts are unchanged', async () => {
    await expectCounts(page, { total: 1, pending: 1, completed: 0 });
  });

  await test.step('When the staff member starts deleting the task again', async () => {
    await page.getByRole('button', { name: `Delete ${deletableTask.title}` }).click();
  });

  await test.step('And the staff member confirms deletion', async () => {
    await page.getByRole('button', { name: 'Delete task' }).click();
  });

  await test.step('Then the task is removed from the list', async () => {
    await expectTaskHidden(page, deletableTask);
  });

  await test.step('And the task counts decrease for the removed task', async () => {
    await expectCounts(page, { total: 0, pending: 0, completed: 0 });
  });

  await test.step('When the staff member reloads the dashboard', async () => {
    await page.reload();
    await expect(page.getByRole('heading', { name: 'Task dashboard' })).toBeVisible();
  });

  await test.step('Then the deleted task does not return', async () => {
    await expectTaskHidden(page, deletableTask);
  });
});
