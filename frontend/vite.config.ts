import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'
import tailwind from '@tailwindcss/vite'

export default defineConfig(({ command }) => ({
  base: command === 'build' ? '/' : process.env.PIKETOPT_PREVIEW_BASE ?? '/',
  plugins: [react(), tailwind()],
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          auth: ['@supabase/supabase-js'],
          charts: ['recharts'],
          markdown: ['react-markdown', 'remark-gfm'],
          react: ['react', 'react-dom', 'react-router-dom'],
        },
      },
    },
  },
  server: {
    host: '127.0.0.1',
    port: Number(process.env.PIKETOPT_VITE_PORT ?? 5173),
    strictPort: true,
    hmr: process.env.PIKETOPT_PREVIEW_BASE ? false : undefined,
    allowedHosts: ['.preview.chatgpt.site'],
    proxy: {
      '/api': { target: process.env.PIKETOPT_API_PROXY ?? 'http://127.0.0.1:8000' },
      ...(process.env.PIKETOPT_E2E_PROXY === '1'
        ? {
            '/auth/v1': { target: process.env.PIKETOPT_API_PROXY ?? 'http://127.0.0.1:8764' },
          }
        : {}),
    },
  },
  test: { environment: 'jsdom', setupFiles: ['./tests/setup.ts'], include: ['tests/**/*.test.{ts,tsx}'] },
}))
