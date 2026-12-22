import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vitest/config'

// Dates are tested where a time-zone mistake would show.
if (process.env.VITEST) process.env.TZ = 'America/Los_Angeles'

const at = (p: string) => fileURLToPath(new URL(p, import.meta.url))

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@kaskad/shared-types': at('../../packages/shared-types/src/index.ts'), '@': at('./src'), zod: at('./node_modules/zod') } },
  server: { port: 5173, proxy: { '/api': process.env.KASKAD_API ?? 'http://127.0.0.1:8017' }, fs: { allow: [at('../..')] } },
  build: { chunkSizeWarningLimit: 1200 },
  test: { environment: 'jsdom', include: ['tests/**/*.test.ts'], env: { TZ: 'America/Los_Angeles' } },
})
