import { defineConfig } from '@playwright/test'

/**
 * End-to-end smoke tests. The backend (HTTP + speech-to-text WebSocket) and the Tobii bridge
 * WebSocket are faked inside the browser (see tests/e2e/fixtures.ts): only the Vite dev
 * server runs. Uses the installed Microsoft Edge (the app's target browser), so no Playwright
 * browser download is needed; set PW_CHANNEL=chromium to use Playwright's own Chromium instead.
 */
const channel = process.env.PW_CHANNEL ?? 'msedge'

export default defineConfig({
  testDir: 'tests/e2e',
  fullyParallel: false,
  workers: 1,
  timeout: 30_000,
  expect: { timeout: 5_000 },
  reporter: [['list']],
  use: {
    baseURL: 'http://localhost:5173',
    channel: channel === 'chromium' ? undefined : channel,
    viewport: { width: 1280, height: 800 },
    locale: 'en-US',
    trace: 'retain-on-failure',
  },
  webServer: {
    command: 'npm run dev',
    url: 'http://localhost:5173',
    reuseExistingServer: true,
    timeout: 60_000,
  },
})
