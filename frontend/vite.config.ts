import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// base './' so the production build loads from file:// inside Electron.
// In browser dev/preview the Vite server proxies /api and /ws to the local backend.
const backend = process.env.JARVIS_BACKEND_URL || 'http://127.0.0.1:8765';

export default defineConfig({
  plugins: [react()],
  base: './',
  server: {
    host: '0.0.0.0',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': { target: backend, changeOrigin: false },
      '/ws': { target: backend, ws: true, changeOrigin: false },
    },
  },
  preview: {
    host: '0.0.0.0',
    port: 4173,
    strictPort: true,
    proxy: {
      '/api': { target: backend, changeOrigin: false },
      '/ws': { target: backend, ws: true, changeOrigin: false },
    },
  },
  build: { outDir: 'dist', emptyOutDir: true, target: 'chrome120', sourcemap: false, chunkSizeWarningLimit: 1800 },
});
