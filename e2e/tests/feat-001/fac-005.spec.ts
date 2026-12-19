import { expect, test } from '@playwright/test';
import { accounts, expectRowDetails, expectTaskVisible, openDashboardAs, openTask, scenarioTasks } from '../../support/helpers';

test('Initial dashboard shows mixed tasks and empty accounts clearly', { tag: ['@FEAT-001', '@FAC-005'] }, async ({
  page,
}) => {
  const [pendingTask, completedTask] = scenarioTasks('FAC-005');

  await test.step('Given a staff member has both Pending and Completed tasks', async () => {
    expect(pendingTask.status).toBe('Pending');
    expect(completedTask.status).toBe('Completed');
  });

  await test.step('When the staff member opens the dashboard', async () => {
    await openDashboardAs(page, accounts.primary);
  });

  await test.step('Then All is selected with no search applied', async () => {
    await expect(page.getByRole('button', { name: 'All' })).toHaveAttribute('aria-pressed', 'true');
    await expect(page.getByLabel('Search tasks')).toHaveValue('');
  });

  await test.step('And the list shows the Pending and Completed tasks', async () => {
    await expectTaskVisible(page, pendingTask);
    await expectTaskVisible(page, completedTask);
  });

  await test.step('And each task shows title, status, priority, and any due date', async () => {
    await expectRowDetails(page, pendingTask);
    await expectRowDetails(page, completedTask);
  });

  await test.step('When the staff member opens the task with a saved description', async () => {
    await openTask(page, pendingTask.title);
  });

  await test.step('Then the saved description is shown', async () => {
    await expect(page.getByLabel('Description')).toHaveValue(pendingTask.description ?? '');
  });

  await test.step('Given a newly invited staff member has no tasks', async () => {
    await page.getByRole('button', { name: 'Close' }).click();
    await page.getByRole('button', { name: 'Sign out' }).click();
    await expect(page.getByRole('heading', { name: 'Welcome to To-Do List Tracker' })).toBeVisible();
  });

  await test.step('When the newly invited staff member opens the dashboard', async () => {
    await openDashboardAs(page, accounts.empty);
  });

  await test.step('Then the dashboard shows No tasks yet', async () => {
    await expect(page.getByRole('heading', { name: 'No tasks yet' })).toBeVisible();
  });

  await test.step('And Add task is available', async () => {
    await expect(page.getByRole('button', { name: 'Add task', exact: true })).toBeVisible();
  });
});
