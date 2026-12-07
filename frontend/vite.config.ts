import react from '@vitejs/plugin-react';
import { loadEnv } from 'vite';
import { defineConfig } from 'vitest/config';

export default defineConfig(({ mode }) => {
  const entorno = loadEnv(mode, process.cwd(), '');
  const proxy = {
    '/api': {
      target: entorno.API_PROXY_TARGET || 'http://127.0.0.1:8000',
      changeOrigin: true,
      rewrite: (ruta: string) => ruta.replace(/^\/api(?=\/|$)/, ''),
    },
  };
  return {
    plugins: [react()],
    test: { environment: 'jsdom', setupFiles: './src/test-setup.ts' },
    server: { host: '127.0.0.1', port: 5173, strictPort: true, proxy },
    preview: { host: '127.0.0.1', port: 4173, strictPort: true, proxy },
  };
});
