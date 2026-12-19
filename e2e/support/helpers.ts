import { expect, type Locator, type Page, test } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import path from 'node:path';

export type SeedTask = {
  id: string;
  title: string;
  description: string | null;
  due_date: string | null;
  priority: 'Low' | 'Medium' | 'High';
  status: 'Pending' | 'Completed';
};

type SeedFile = {
  records: SeedTask[];
  scenarios: Record<string, string[]>;
};

export const accounts = {
  primary: {
    email: 'primary.staff@example.test',
    password: 'primary-password',
  },
  secondary: {
    email: 'secondary.staff@example.test',
    password: 'secondary-password',
  },
  empty: {
    email: 'empty.staff@example.test',
    password: 'empty-password',
  },
  preview: {
    email: 'preview.staff@example.test',
    password: 'preview-password',
  },
};

export const seed: SeedFile = JSON.parse(
  readFileSync(
    path.resolve(__dirname, '../fixtures/feat-001-private-task-management.seed.json'),
    'utf8',
  ),
);

export function resetE2eData(facId?: string) {
  const args = [path.resolve(__dirname, 'seed_e2e.py')];
  if (facId) {
    args.push(facId);
  }
  execFileSync('python3', args, {
    cwd: path.resolve(__dirname, '../..'),
    stdio: 'inherit',
  });
}

export function scenarioTasks(facId: string) {
  const ids = seed.scenarios[facId] ?? [];
  return ids.map((id) => {
    const taskRecord = seed.records.find((record) => record.id === id);
    if (!taskRecord) {
      throw new Error(`Seed task not found: ${id}`);
    }
    return taskRecord;
  });
}

export async function signInViaPreview(
  page: Page,
  account: { email: string; password: string } = accounts.primary,
) {
  await page.goto('/');
  await page.getByRole('link', { name: 'Sign in' }).click();
  await expect(page.getByRole('heading', { name: 'Preview sign in' })).toBeVisible();
  await page.getByLabel('Email').fill(account.email);
  await page.getByLabel('Password').fill(account.password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('heading', { name: 'Task dashboard' })).toBeVisible();
  await expect(page.getByRole('status').filter({ hasText: 'Loading tasks' })).toBeHidden();
}

export async function openDashboardAs(
  page: Page,
  account: { email: string; password: string } = accounts.primary,
) {
  await signInViaPreview(page, account);
  await expect(page.getByRole('heading', { name: 'My tasks' })).toBeVisible();
}

export async function openAddTaskDialog(page: Page) {
  await page.getByRole('button', { name: 'Add task from dashboard' }).click();
  await expect(page.getByRole('dialog', { name: 'Add task' })).toBeVisible();
}

export async function openTask(page: Page, title: string) {
  await page.getByRole('button', { name: title, exact: true }).click();
  await expect(page.getByRole('dialog', { name: 'Edit task' })).toBeVisible();
}

export async function openEditTask(page: Page, title: string) {
  await page.getByRole('button', { name: `Edit ${title}` }).click();
  await expect(page.getByRole('dialog', { name: 'Edit task' })).toBeVisible();
}

export function taskRow(page: Page, title: string): Locator {
  return page.getByRole('row').filter({
    has: page.getByRole('button', { name: title, exact: true }),
  });
}

export async function expectTaskVisible(page: Page, task: SeedTask | string) {
  const title = typeof task === 'string' ? task : task.title;
  await expect(page.getByRole('button', { name: title, exact: true })).toBeVisible();
}

export async function expectTaskHidden(page: Page, task: SeedTask | string) {
  const title = typeof task === 'string' ? task : task.title;
  await expect(page.getByRole('button', { name: title, exact: true })).toHaveCount(0);
}

export async function expectRowDetails(page: Page, task: SeedTask) {
  const row = taskRow(page, task.title);
  await expect(row.getByText(task.status)).toBeVisible();
  await expect(row.getByText(task.priority)).toBeVisible();
  if (task.due_date === null) {
    await expect(row.getByLabel('No due date')).toBeVisible();
  } else {
    await expect(row.locator(`time[datetime="${task.due_date}"]`)).toBeVisible();
  }
}

export async function expectCounts(
  page: Page,
  counts: { total: number; pending: number; completed: number; overdue?: number },
) {
  await expect(page.getByLabel(`Total: ${counts.total}`)).toBeVisible();
  await expect(page.getByLabel(`Pending: ${counts.pending}`)).toBeVisible();
  await expect(page.getByLabel(`Completed: ${counts.completed}`)).toBeVisible();
  if (counts.overdue !== undefined) {
    await expect(page.getByLabel(`Overdue: ${counts.overdue}`)).toBeVisible();
  }
}

export async function saveDialog(page: Page, buttonName = /Save task|Save changes/) {
  await page.getByRole('button', { name: buttonName }).click();
}

export async function mockLocalDate(page: Page, isoDate: string) {
  await page.addInitScript((dateValue) => {
    const OriginalDate = Date;
    const fixedTime = new OriginalDate(`${dateValue}T12:00:00`).getTime();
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
  }, isoDate);
}

test.beforeEach(async ({}, testInfo) => {
  const facId = path.basename(testInfo.file, '.spec.ts').toUpperCase();
  resetE2eData(facId);
});
