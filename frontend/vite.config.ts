import path from 'node:path'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import frappeui from 'frappe-ui/vite'
import { VitePWA } from 'vite-plugin-pwa'

// The frontend lives at the repo root (/frontend), next to apps/aqar, so the
// build output paths are given explicitly instead of being auto-detected.
const appDir = path.resolve(__dirname, '../apps/aqar/aqar')

// Frappe backend the dev server proxies to. Inside docker-compose this is
// http://frappe:8000; on a local bench it is the default http://127.0.0.1:8000.
const frappeUrl = process.env.FRAPPE_URL || 'http://127.0.0.1:8000'
const frappeSite = process.env.FRAPPE_SITE || 'aqar.local'

export default defineConfig({
  plugins: [
    frappeui({
      frontendRoute: '/m',
      // We proxy ourselves (below) so the target and site can come from env.
      frappeProxy: false,
      buildConfig: {
        outDir: path.join(appDir, 'public', 'frontend'),
        indexHtmlPath: path.join(appDir, 'www', 'm.html'),
        baseUrl: '/assets/aqar/frontend/',
      },
    }),
    vue(),
    // Builds src/sw.ts into public/frontend/sw.js with the precache list injected.
    // The manifest and /m/sw.js URL come from the backend (aqar/pwa.py).
    VitePWA({
      strategies: 'injectManifest',
      srcDir: 'src',
      filename: 'sw.ts',
      injectRegister: false,
      manifest: false,
      injectManifest: {
        globPatterns: ['**/*.{js,css,woff2,png,svg}'],
        // Leaflet, frappe-ui and Sentry chunks are big; Sentry is fetched only when enabled.
        globIgnores: ['**/sw.js', '**/sentry-*', '**/*Italic*'],
        maximumFileSizeToCacheInBytes: 4 * 1024 * 1024,
        // The worker lives at /m/sw.js but the files at /assets/aqar/frontend/.
        modifyURLPrefix: { '': '/assets/aqar/frontend/' },
      },
      devOptions: { enabled: false },
    }),
  ],
  build: {
    rollupOptions: {
      output: {
        // Own chunk so the service worker can skip it (only fetched when Sentry is on).
        manualChunks: (id: string) => (id.includes('node_modules/@sentry') ? 'sentry' : undefined),
      },
    },
  },
  resolve: {
    alias: { '@': path.resolve(__dirname, 'src') },
  },
  server: {
    port: 8080,
    host: true,
    proxy: {
      '^/(app|desk|login|api|assets|files|private|socket.io)': {
        target: frappeUrl,
        ws: true,
        changeOrigin: false,
        headers: { 'X-Frappe-Site-Name': frappeSite },
      },
      // The manifest is built by the backend from App Settings.
      '^/m/manifest\\.webmanifest$': {
        target: frappeUrl,
        changeOrigin: false,
        headers: { 'X-Frappe-Site-Name': frappeSite },
      },
    },
  },
  test: {
    include: ['src/**/*.test.ts'],
  },
})
