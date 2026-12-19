import { expect, test } from '@playwright/test';
import { accounts, expectCounts, mockLocalDate, openDashboardAs, scenarioTasks, taskRow } from '../../support/helpers';

test('Whole-list counts include overdue boundaries across local dates', { tag: ['@FEAT-001', '@FAC-012'] }, async ({
  page,
}) => {
  const [, todayTask] = scenarioTasks('FAC-012');

  await test.step("Given the staff member's local date is March 10, 2026", async () => {
    await mockLocalDate(page, '2026-03-10');
  });

  await test.step('And the staff member has a Pending task due yesterday', async () => {
    expect(scenarioTasks('FAC-012')[0].due_date).toBe('2026-03-09');
  });

  await test.step('And the staff member has a Pending task due today', async () => {
    expect(todayTask.due_date).toBe('2026-03-10');
  });

  await test.step('And the staff member has a Pending task with no due date', async () => {
    expect(scenarioTasks('FAC-012')[2].due_date).toBeNull();
  });

  await test.step('And the staff member has a Completed task due yesterday', async () => {
    expect(scenarioTasks('FAC-012')[3].status).toBe('Completed');
  });

  await test.step('When the staff member opens the dashboard', async () => {
    await openDashboardAs(page, accounts.primary);
  });

  await test.step('Then Total is 4', async () => {
    await expect(page.getByLabel('Total: 4')).toBeVisible();
  });

  await test.step('And Pending is 3', async () => {
    await expect(page.getByLabel('Pending: 3')).toBeVisible();
  });

  await test.step('And Completed is 1', async () => {
    await expect(page.getByLabel('Completed: 1')).toBeVisible();
  });

  await test.step('And Overdue is 1', async () => {
    await expect(page.getByLabel('Overdue: 1')).toBeVisible();
  });

  await test.step('When the staff member changes the status filter', async () => {
    await page.getByRole('button', { name: 'Pending' }).click();
  });

  await test.step('And the staff member searches for a title that no task has', async () => {
    await page.getByLabel('Search tasks').fill('no such overdue boundary task');
  });

  await test.step('Then Total is still 4', async () => {
    await expect(page.getByLabel('Total: 4')).toBeVisible();
  });

  await test.step('And Pending is still 3', async () => {
    await expect(page.getByLabel('Pending: 3')).toBeVisible();
  });

  await test.step('And Completed is still 1', async () => {
    await expect(page.getByLabel('Completed: 1')).toBeVisible();
  });

  await test.step('And Overdue is still 1', async () => {
    await expect(page.getByLabel('Overdue: 1')).toBeVisible();
  });

  await test.step('When the staff member views the same list on March 11, 2026', async () => {
    await page.addInitScript(() => {
      const OriginalDate = Date;
      const fixedTime = new OriginalDate('2026-03-11T12:00:00').getTime();
      class MockDate extends OriginalDate {
        constructor(...args: ConstructorParameters<typeof Date>) {
          if (args.length === 0) {
            super(fixedTime);
            return;
          }
          super(...args);
        }
        static now() {
          return fixedTime;
        }
      }
      MockDate.UTC = OriginalDate.UTC;
      MockDate.parse = OriginalDate.parse;
      Object.setPrototypeOf(MockDate, OriginalDate);
      window.Date = MockDate as DateConstructor;
    });
    await page.reload();
  });

  await test.step('Then the still-Pending task due March 10, 2026 counts as overdue', async () => {
    await expect(page.getByLabel('Overdue: 2')).toBeVisible();
    await expect(taskRow(page, todayTask.title).getByText('Overdue')).toBeVisible();
  });

  await test.step('When the staff member completes that task', async () => {
    await page.getByRole('button', { name: 'Pending' }).click();
    await page.getByRole('button', { name: `Mark ${todayTask.title} as Completed` }).click();
  });

  await test.step('Then Overdue decreases by one', async () => {
    await expect(page.getByLabel('Overdue: 1')).toBeVisible();
  });
});
