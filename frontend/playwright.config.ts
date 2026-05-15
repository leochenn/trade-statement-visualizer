import { defineConfig, devices } from '@playwright/test'
import process from 'node:process'

const browserChannel = process.env.PLAYWRIGHT_BROWSER_CHANNEL ?? 'msedge'
const e2ePort = 5175
const baseURL = process.env.E2E_BASE_URL ?? `http://127.0.0.1:${e2ePort}`

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  expect: {
    timeout: 5_000,
  },
  fullyParallel: true,
  reporter: [['list']],
  use: {
    baseURL,
    screenshot: 'only-on-failure',
    trace: 'on-first-retry',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'], channel: browserChannel },
    },
  ],
})
