import { expect, test } from '@playwright/test';
import { accounts, expectTaskHidden, expectTaskVisible, openAddTaskDialog, openDashboardAs, openEditTask, scenarioTasks, taskRow } from '../../support/helpers';

test('Failed saves keep entered values without pretending they were saved', { tag: ['@FEAT-001', '@FAC-007'] }, async ({
  page,
}) => {
  const [, editableTask] = scenarioTasks('FAC-007');

  await test.step('Given a signed-in staff member has entered a new task title Repair counter display', async () => {
    await openDashboardAs(page, accounts.primary);
    await openAddTaskDialog(page);
    await page.getByLabel('Title').fill('Repair counter display retry');
  });

  await test.step('And saving new tasks is temporarily unavailable', async () => {
    await page.route('**/api/v1/tasks', async (route) => {
      if (route.request().method() === 'POST') {
        await route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Unable to save task.' }) });
        return;
      }
      await route.fallback();
    });
  });

  await test.step('When the staff member tries to save the new task', async () => {
    await page.getByRole('button', { name: 'Save task' }).click();
  });

  await test.step('Then a save error is shown', async () => {
    await expect(page.getByRole('alert')).toHaveText('Unable to save task.');
  });

  await test.step('And Repair counter display remains in the form for retry', async () => {
    await expect(page.getByLabel('Title')).toHaveValue('Repair counter display retry');
  });

  await test.step('And Repair counter display is not shown as a saved task', async () => {
    await page.getByRole('button', { name: 'Cancel' }).click();
    await expectTaskHidden(page, 'Repair counter display retry');
  });

  await test.step('Given the staff member is editing an existing task', async () => {
    await openEditTask(page, editableTask.title);
    await page.getByLabel('Title').fill('Updated window signage');
    await page.getByLabel('Description').fill('Revised sign card details.');
    await page.getByLabel('Due date').fill('2026-03-20');
    await page.getByLabel('Priority').selectOption('High');
  });

  await test.step('And saving edits is temporarily unavailable', async () => {
    await page.route('**/api/v1/tasks/*', async (route) => {
      if (route.request().method() === 'PATCH') {
        await route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Unable to save task.' }) });
        return;
      }
      await route.fallback();
    });
  });

  await test.step('When the staff member tries to save revised task details', async () => {
    await page.getByRole('button', { name: 'Save changes' }).click();
  });

  await test.step('Then an edit error is shown', async () => {
    await expect(page.getByRole('alert')).toHaveText('Unable to save task.');
  });

  await test.step('And the revised details remain in the form for retry', async () => {
    await expect(page.getByLabel('Title')).toHaveValue('Updated window signage');
    await expect(page.getByLabel('Description')).toHaveValue('Revised sign card details.');
    await expect(page.getByLabel('Due date')).toHaveValue('2026-03-20');
    await expect(page.getByLabel('Priority')).toHaveValue('High');
  });

  await test.step('And the dashboard still shows the previously saved task details', async () => {
    await page.getByRole('button', { name: 'Cancel' }).click();
    await expectTaskVisible(page, editableTask);
    await expect(taskRow(page, editableTask.title).getByText(editableTask.priority)).toBeVisible();
  });
});
