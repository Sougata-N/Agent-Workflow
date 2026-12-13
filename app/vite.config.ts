import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Base path is set at build time: BASE_PATH=/Agent-Workflow/ for GitHub Pages.
export default defineConfig({
  base: process.env.BASE_PATH ?? './',
  publicDir: '../public',
  plugins: [react()],
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setup.ts'],
  },
} as never)
