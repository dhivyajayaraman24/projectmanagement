/* global process */
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  define: {
    'globalThis.__BUILDIQ_PREVIEW_MODE__': JSON.stringify(
      process.env.BUILDIQ_PREVIEW_MODE ?? '',
    ),
  },
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/auth': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
});
