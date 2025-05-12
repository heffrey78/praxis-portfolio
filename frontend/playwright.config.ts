import { defineConfig, devices } from '@playwright/test';
import path from 'path';
import { fileURLToPath } from 'url';

// Ensure NODE_ENV is set to test
process.env.NODE_ENV = 'test';

const CI = process.env.CI === 'true';
const __dirname = path.dirname(fileURLToPath(import.meta.url));

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: !CI,
  forbidOnly: !!CI,
  retries: CI ? 2 : 0,
  workers: CI ? 1 : undefined,
  reporter: [
    ["html", { open: "never" }], // Generate HTML but never open/serve it
    ["list"], // Show progress in terminal
  ],
  use: {
    baseURL: "http://localhost:5174",
    trace: CI ? "retain-on-failure" : "on-first-retry",
    video: CI ? "retain-on-failure" : "on-first-retry",
    screenshot: CI ? "only-on-failure" : "on",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
    {
      name: "firefox",
      use: { ...devices["Desktop Firefox"] },
    },
    {
      name: "webkit",
      use: { ...devices["Desktop Safari"] },
    },
  ],
  webServer: {
    command:
      "lsof -t -i:5174 | xargs -r kill -9 || true; VITE_TEST=1 npm run dev -- --port 5174",
    url: "http://localhost:5174",
    reuseExistingServer: !CI,
    timeout: 180 * 1000, // 3 minutes
    stdout: "pipe",
    stderr: "pipe",
    env: {
      NODE_ENV: "test",
      VITE_NODE_ENV: "development",
      VITE_API_URL: "http://localhost:8080",
      PORT: "5174",
    },
  },
}); 