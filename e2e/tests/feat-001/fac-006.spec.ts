import { expect, test } from '@playwright/test';
import { accounts, expectTaskVisible, openAddTaskDialog, openDashboardAs, openTask } from '../../support/helpers';

test('Creating tasks applies defaults, preserves details, and rejects blank titles', { tag: ['@FEAT-001', '@FAC-006'] }, async ({
  page,
}) => {
  let taskCount = 0;

  await test.step('Given a signed-in staff member is adding a task', async () => {
    await openDashboardAs(page, accounts.primary);
    taskCount = await page.getByRole('row').filter({ has: page.getByRole('button') }).count();
    await openAddTaskDialog(page);
  });

  await test.step('When the staff member saves a task with only the title Call supplier', async () => {
    await page.getByLabel('Title').fill('Call supplier');
    await page.getByRole('button', { name: 'Save task' }).click();
  });

  await test.step('Then the new task is Pending', async () => {
    await expect(page.getByRole('dialog', { name: 'Add task' })).toHaveCount(0);
    const row = page.getByRole('row').filter({ has: page.getByRole('button', { name: 'Call supplier', exact: true }) });
    await expect(row.getByText('Pending')).toBeVisible();
  });

  await test.step('And the new task has Medium priority', async () => {
    const row = page.getByRole('row').filter({ has: page.getByRole('button', { name: 'Call supplier', exact: true }) });
    await expect(row.getByText('Medium')).toBeVisible();
  });

  await test.step('And the new task has no description or due date', async () => {
    const row = page.getByRole('row').filter({ has: page.getByRole('button', { name: 'Call supplier', exact: true }) });
    await expect(row.getByLabel('No due date')).toBeVisible();
    await openTask(page, 'Call supplier');
    await expect(page.getByLabel('Description')).toHaveValue('');
    await expect(page.getByLabel('Due date')).toHaveValue('');
    await page.getByRole('button', { name: 'Close' }).click();
  });

  await test.step('When the staff member saves a task with a title, description, due date, and High priority', async () => {
    await openAddTaskDialog(page);
    await page.getByLabel('Title').fill('Complete order form');
    await page.getByLabel('Description').fill('Include the weekly seasonal item quantities.');
    await page.getByLabel('Due date').fill('2026-03-14');
    await page.getByLabel('Priority').selectOption('High');
    await page.getByRole('button', { name: 'Save task' }).click();
  });

  await test.step('And the staff member reopens that task', async () => {
    await expectTaskVisible(page, 'Complete order form');
    await openTask(page, 'Complete order form');
  });

  await test.step('Then the saved description, due date, and High priority are still shown', async () => {
    await expect(page.getByLabel('Description')).toHaveValue('Include the weekly seasonal item quantities.');
    await expect(page.getByLabel('Due date')).toHaveValue('2026-03-14');
    await expect(page.getByLabel('Priority')).toHaveValue('High');
    await page.getByRole('button', { name: 'Close' }).click();
  });

  await test.step('When the staff member tries to save a task with an empty title', async () => {
    await openAddTaskDialog(page);
    await page.getByLabel('Title').fill('');
    await page.getByRole('button', { name: 'Save task' }).click();
  });

  await test.step('Then the title is identified as required', async () => {
    await expect(page.getByText('Title is required.')).toBeVisible();
    await expect(page.getByLabel('Title')).toBeFocused();
  });

  await test.step('And no new task is added', async () => {
    await page.getByRole('button', { name: 'Cancel' }).click();
    await expect(page.getByRole('row').filter({ has: page.getByRole('button') })).toHaveCount(taskCount + 2);
  });

  await test.step('When the staff member tries to save a task with only whitespace for the title', async () => {
    await openAddTaskDialog(page);
    await page.getByLabel('Title').fill('   ');
    await page.getByRole('button', { name: 'Save task' }).click();
  });

  await test.step('Then the title is identified as required', async () => {
    await expect(page.getByText('Title is required.')).toBeVisible();
    await expect(page.getByLabel('Title')).toBeFocused();
  });

  await test.step('And no new task is added', async () => {
    await page.getByRole('button', { name: 'Cancel' }).click();
    await expect(page.getByRole('row').filter({ has: page.getByRole('button') })).toHaveCount(taskCount + 2);
  });
});
