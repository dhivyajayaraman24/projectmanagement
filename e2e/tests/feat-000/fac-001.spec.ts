import { expect, test, type APIResponse } from '@playwright/test';
import { readFileSync } from 'node:fs';
import path from 'node:path';

const seed = JSON.parse(
  readFileSync(
    path.resolve(__dirname, '../../fixtures/feat-000-application-foundation.seed.json'),
    'utf8',
  ),
) as { scenarios: Record<string, unknown[]> };

test('Preview health check reports the application is ready', { tag: ['@FEAT-000', '@FAC-001'] }, async ({
  page,
}) => {
  let response: APIResponse;
  let responseBody: unknown;

  await test.step('Given the application preview is running', async () => {
    expect(seed.scenarios['FAC-001']).toEqual([]);

    await page.goto('/');
    await expect(page.getByRole('heading', { name: 'To-Do List Tracker' })).toBeVisible();
  });

  await test.step('When a client requests /api/health', async () => {
    response = await page.request.get('/api/health');
    responseBody = await response.json();
  });

  await test.step('Then the response status is 200', async () => {
    expect(response.status()).toBe(200);
  });

  await test.step('And the response body reports status ok', async () => {
    expect(responseBody).toEqual({ status: 'ok' });
  });
});
