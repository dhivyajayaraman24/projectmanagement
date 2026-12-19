import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  workers: 1,
  fullyParallel: false,
  retries: 0,
  use: {
    baseURL: 'http://127.0.0.1:4173',
    headless: true,
    trace: 'on',
    screenshot: 'on',
    video: 'on',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  webServer: [
    {
      command:
        "bash -lc 'if [ ! -d frontend/node_modules ]; then npm --prefix frontend ci; fi; npm --prefix frontend run build; python -m venv e2e/.tmp/backend-venv; e2e/.tmp/backend-venv/bin/pip install -r backend/requirements.txt; e2e/.tmp/backend-venv/bin/python -m uvicorn backend.api.main:app --host 127.0.0.1 --port 4173'",
      cwd: '..',
      url: 'http://127.0.0.1:4173/api/health',
      reuseExistingServer: false,
      timeout: 180000,
    },
  ],
});
