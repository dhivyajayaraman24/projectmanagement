import { expect, test } from '@playwright/test';
import { accounts, expectTaskHidden, expectTaskVisible, openDashboardAs, openEditTask, openTask, scenarioTasks } from '../../support/helpers';

test('Editing updates the same task and protects the saved title', { tag: ['@FEAT-001', '@FAC-008'] }, async ({
  page,
}) => {
  const [editableTask] = scenarioTasks('FAC-008');

  await test.step('Given a signed-in staff member has an existing editable task', async () => {
    await openDashboardAs(page, accounts.primary);
    await expectTaskVisible(page, editableTask);
  });

  await test.step('When the staff member changes the title, description, due date, and priority', async () => {
    await openEditTask(page, editableTask.title);
    await page.getByLabel('Title').fill('Refresh front window signage');
    await page.getByLabel('Description').fill('Print and hang updated weekend hours.');
    await page.getByLabel('Due date').fill('2026-03-18');
    await page.getByLabel('Priority').selectOption('High');
  });

  await test.step('And the staff member saves the task', async () => {
    await page.getByRole('button', { name: 'Save changes' }).click();
  });

  await test.step('Then the updated task appears without a duplicate', async () => {
    await expectTaskVisible(page, 'Refresh front window signage');
    await expectTaskHidden(page, editableTask.title);
  });

  await test.step('When the staff member reloads the dashboard and reopens the task', async () => {
    await page.reload();
    await expect(page.getByRole('heading', { name: 'Task dashboard' })).toBeVisible();
    await openTask(page, 'Refresh front window signage');
  });

  await test.step('Then the updated values are still shown', async () => {
    await expect(page.getByLabel('Title')).toHaveValue('Refresh front window signage');
    await expect(page.getByLabel('Description')).toHaveValue('Print and hang updated weekend hours.');
    await expect(page.getByLabel('Due date')).toHaveValue('2026-03-18');
    await expect(page.getByLabel('Priority')).toHaveValue('High');
  });

  await test.step('When the staff member clears the description and due date', async () => {
    await page.getByLabel('Description').fill('');
    await page.getByLabel('Due date').fill('');
  });

  await test.step('And the staff member saves the task', async () => {
    await page.getByRole('button', { name: 'Save changes' }).click();
  });

  await test.step('Then the task reopens with no description or due date', async () => {
    await openTask(page, 'Refresh front window signage');
    await expect(page.getByLabel('Description')).toHaveValue('');
    await expect(page.getByLabel('Due date')).toHaveValue('');
  });

  await test.step('When the staff member tries to save the task with a blank title', async () => {
    await page.getByLabel('Title').fill(' ');
    await page.getByRole('button', { name: 'Save changes' }).click();
  });

  await test.step('Then the title is identified as required', async () => {
    await expect(page.getByText('Title is required.')).toBeVisible();
  });

  await test.step('And the previously saved task title remains intact', async () => {
    await page.getByRole('button', { name: 'Cancel' }).click();
    await expectTaskVisible(page, 'Refresh front window signage');
  });
});
