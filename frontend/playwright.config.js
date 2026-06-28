// Playwright config for Agroshop frontend E2E
/** @type {import('@playwright/test').PlaywrightTestConfig} */
module.exports = {
  testDir: './tests/e2e',
  timeout: 30 * 1000,
  retries: 0,
  use: {
    headless: true,
    viewport: { width: 1280, height: 800 },
    actionTimeout: 10 * 1000,
    baseURL: process.env.PLAYWRIGHT_BASE_URL || 'http://localhost:3000',
    launchOptions: {
      args: [
        '--allow-insecure-localhost',
        '--unsafely-treat-insecure-origin-as-secure=http://localhost:3000',
        '--unsafely-treat-insecure-origin-as-secure=http://localhost:8000',
      ],
    },
  },
  webServer: {
    command: 'npx serve -s build -l 3000',
    port: 3000,
    reuseExistingServer: !process.env.CI,
  },
  projects: [
    {
      name: 'chromium',
      use: { browserName: 'chromium', channel: 'chrome' },
    },
  ],
};
