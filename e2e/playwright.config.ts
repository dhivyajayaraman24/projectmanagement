import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  globalSetup: './global-setup.ts',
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
        "bash -lc 'if [ ! -d frontend/node_modules ]; then npm --prefix frontend ci; fi; BUILDIQ_PREVIEW_MODE=local npm --prefix frontend run build; python -m venv e2e/.tmp/backend-venv; e2e/.tmp/backend-venv/bin/pip install -r backend/requirements.txt; BUILDIQ_PREVIEW_MODE=local SHOW_LOGIN_CREDENTIALS=true SEED_ADMIN_EMAIL=preview.staff@example.test SEED_ADMIN_PASSWORD=preview-password SEED_ADMIN_ROLE=preview_admin PREVIEW_SQLITE_PATH=e2e/.tmp/preview.sqlite3 DATABASE_URL=sqlite:///$(pwd)/e2e/.tmp/tasks.sqlite3 DELETION_LEDGER_URL=sqlite:///$(pwd)/e2e/.tmp/deletion-ledger.sqlite3 PYTHONPATH=backend e2e/.tmp/backend-venv/bin/python -m uvicorn api.main:app --host 127.0.0.1 --port 4173'",
      cwd: '..',
      url: 'http://127.0.0.1:4173/api/health',
      reuseExistingServer: false,
      timeout: 180000,
    },
  ],
});
