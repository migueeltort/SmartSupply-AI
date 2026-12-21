import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

const target = process.env.SS_API_URL ?? 'http://127.0.0.1:8000'
if (!/^http:\/\/(127\.0\.0\.1|localhost):[0-9]{1,5}$/.test(target)) {
  throw new Error('SS_API_URL must point to a local HTTP port')
}
const proxy = Object.fromEntries(['/api/', '/ready', '/health', '/docs', '/openapi.json'].map(path => [path, { target, changeOrigin: false }]))
export default defineConfig({
  plugins: [react()],
  server: { cors: false, host: '127.0.0.1', port: 5173, strictPort: true, proxy },
  preview: { cors: false, host: '127.0.0.1', proxy },
  test: { environment: 'jsdom', include: ['src/**/*.test.tsx'], setupFiles: ['./src/setup.ts'], maxWorkers: 2 }
})
