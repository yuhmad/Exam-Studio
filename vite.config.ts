import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { localMaterialsPlugin } from './scripts/vite-local-materials';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

function resolveManualChunk(id: string): string | undefined {
  if (!id.includes('node_modules')) return undefined;

  if (id.includes('/pdfjs-dist/')) return 'pdfjs';
  if (id.includes('/katex/')) return 'katex';
  if (id.includes('/dexie/')) return 'dexie';
  if (id.includes('/lucide-react/')) return 'lucide';
  if (
    id.includes('/react/') ||
    id.includes('/react-dom/') ||
    id.includes('/react-router/') ||
    id.includes('/react-router-dom/') ||
    id.includes('/scheduler/')
  ) {
    return 'react-vendor';
  }
  return undefined;
}

export default defineConfig({
  plugins: [react(), localMaterialsPlugin({ rootDir: __dirname })],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
      '@shared': path.resolve(__dirname, 'shared'),
    },
  },
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: false,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8787',
        changeOrigin: false,
      },
    },
    watch: {
      ignored: [
        '**/CNPM IT3180/**',
        '**/ML&DM IT3190/**',
        '**/PTTKHT IT3120/**',
        '**/.wrangler/**',
        '**/playwright-report/**',
        '**/test-results/**',
      ],
    },
  },
  preview: {
    host: '127.0.0.1',
    port: 4173,
    strictPort: false,
  },
  worker: {
    format: 'es',
  },
  optimizeDeps: {
    esbuildOptions: {
      target: 'es2022',
    },
  },
  build: {
    target: 'es2022',
    outDir: 'dist',
    emptyOutDir: true,
    sourcemap: false,
    // PDF.js worker and font subsets are split out; warn cleanly on bloated app chunks.
    chunkSizeWarningLimit: 600,
    rollupOptions: {
      output: {
        manualChunks: resolveManualChunk,
      },
    },
  },
});
