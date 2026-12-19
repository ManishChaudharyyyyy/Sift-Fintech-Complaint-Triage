import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const projectDir = path.dirname(fileURLToPath(import.meta.url))

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(projectDir, './src'),
    },
  },
  server: {
    port: 5173,
    proxy: {
      '/triage': 'http://localhost:8000',
      '/complaints': 'http://localhost:8000',
      '/actions': 'http://localhost:8000',
      '/queue': 'http://localhost:8000',
      '/metrics': 'http://localhost:8000',
      '/simulate': 'http://localhost:8000',
      '/uploads': 'http://localhost:8000',
      '/audit_log': 'http://localhost:8000',
      '/api': 'http://localhost:8000',
      '/health': 'http://localhost:8000',
    },
  },
  build: {
    outDir: '../app/static',
    emptyOutDir: true,
  },
})
