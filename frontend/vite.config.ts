import path from 'node:path'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import frappeui from 'frappe-ui/vite'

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
      frontendRoute: '/aqar',
      // We proxy ourselves (below) so the target and site can come from env.
      frappeProxy: false,
      buildConfig: {
        outDir: path.join(appDir, 'public', 'frontend'),
        indexHtmlPath: path.join(appDir, 'www', 'aqar.html'),
        baseUrl: '/assets/aqar/frontend/',
      },
    }),
    vue(),
  ],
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
    },
  },
})
