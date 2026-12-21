import { defineConfig } from '@playwright/test'

const release = process.env.SS_E2E === 'uci-v2' ? 'uci-v2' : 'demo'
export default defineConfig({
  testDir: 'e2e',
  workers: 1,
  timeout: 60000,
  use: {
    baseURL: 'http://127.0.0.1:5173',
    browserName: 'chromium',
    contextOptions: { reducedMotion: 'reduce' }
  },
  projects: [
    { name: 'desktop', use: { viewport: { width: 1440, height: 1000 } } },
    { name: 'mobile', use: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } }
  ],
  webServer: [
    {
      command: 'bash ../scripts/postgres-local ' + release,
      url: 'http://127.0.0.1:8000/ready',
      timeout: 600000,
      reuseExistingServer: false,
      gracefulShutdown: { signal: 'SIGTERM', timeout: 15000 }
    },
    { command: 'npm run dev', url: 'http://127.0.0.1:5173', reuseExistingServer: false }
  ]
})
