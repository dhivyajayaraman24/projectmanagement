import { execFileSync } from 'node:child_process';
import path from 'node:path';

export default async function globalSetup() {
  execFileSync('python3', [path.resolve(__dirname, 'support/seed_e2e.py')], {
    cwd: path.resolve(__dirname, '..'),
    stdio: 'inherit',
  });
}
