import path from 'path'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'
export default defineConfig({
  plugins: [react()],
  resolve: { alias: { '@': path.resolve(__dirname) } },
  test: { environment: 'jsdom', environmentOptions: { jsdom: { url: 'http://localhost:3000' } }, globals: true, include: ['e2e-ui/**/*.test.tsx'], testTimeout: 120000, setupFiles: ['e2e-ui/setup.tsx'] },
})
