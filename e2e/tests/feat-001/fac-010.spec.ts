import { expect, test } from '@playwright/test';
import { accounts, expectCounts, openDashboardAs, scenarioTasks, taskRow } from '../../support/helpers';

test('Staff complete and reopen a task with persistent counts', { tag: ['@FEAT-001', '@FAC-010'] }, async ({
  page,
}) => {
  const [pendingTask] = scenarioTasks('FAC-010');

  await test.step('Given a signed-in staff member has a Pending task', async () => {
    await openDashboardAs(page, accounts.primary);
    await expect(taskRow(page, pendingTask.title).getByText('Pending')).toBeVisible();
    await expectCounts(page, { total: 1, pending: 1, completed: 0 });
  });

  await test.step('When the staff member marks the task Completed', async () => {
    await page.getByRole('button', { name: `Mark ${pendingTask.title} as Completed` }).click();
  });

  await test.step('Then the task moves from Pending to Completed', async () => {
    await expect(taskRow(page, pendingTask.title).getByText('Completed')).toBeVisible();
  });

  await test.step('And Pending decreases by one', async () => {
    await expect(page.getByLabel('Pending: 0')).toBeVisible();
  });

  await test.step('And Completed increases by one', async () => {
    await expect(page.getByLabel('Completed: 1')).toBeVisible();
  });

  await test.step('And Total is unchanged', async () => {
    await expect(page.getByLabel('Total: 1')).toBeVisible();
  });

  await test.step('When the staff member moves the task back to Pending', async () => {
    await page.getByRole('button', { name: `Move ${pendingTask.title} to Pending` }).click();
  });

  await test.step('Then the task moves from Completed to Pending', async () => {
    await expect(taskRow(page, pendingTask.title).getByText('Pending')).toBeVisible();
  });

  await test.step('And Pending increases by one', async () => {
    await expect(page.getByLabel('Pending: 1')).toBeVisible();
  });

  await test.step('And Completed decreases by one', async () => {
    await expect(page.getByLabel('Completed: 0')).toBeVisible();
  });

  await test.step('And Total is unchanged', async () => {
    await expect(page.getByLabel('Total: 1')).toBeVisible();
  });

  await test.step('When the staff member reloads the dashboard', async () => {
    await page.reload();
    await expect(page.getByRole('heading', { name: 'Task dashboard' })).toBeVisible();
  });

  await test.step('Then the task is still Pending', async () => {
    await expect(taskRow(page, pendingTask.title).getByText('Pending')).toBeVisible();
  });
});
