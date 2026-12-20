import path from 'node:path'
import { defineConfig, type Plugin } from 'vite'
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

// `vite build --mode native` builds the store apps' bundle (Capacitor) into
// frontend/dist-native: plain index.html at '/', no Jinja boot data, no service
// worker. API calls go to AQAR_API_URL (see src/lib/native.ts and docs/MOBILE.md).
export default defineConfig(({ mode }) => {
  const native = mode === 'native'
  if (native && !process.env.AQAR_API_URL) {
    throw new Error('AQAR_API_URL is required for the native build, e.g. https://example.com')
  }
  return {
    define: {
      __NATIVE__: JSON.stringify(native),
      __API_URL__: JSON.stringify(native ? process.env.AQAR_API_URL!.replace(/\/+$/, '') : ''),
      // Store builds have no Jinja boot block, so identity and Sentry are baked in.
      __NATIVE_BOOT__: JSON.stringify(
        native
          ? {
              app_name: process.env.AQAR_APP_NAME || '',
              theme_color: process.env.AQAR_THEME_COLOR || '',
              sentry: process.env.AQAR_SENTRY_DSN
                ? {
                    dsn: process.env.AQAR_SENTRY_DSN,
                    environment: process.env.AQAR_ENVIRONMENT || 'production',
                    release: process.env.AQAR_RELEASE || null,
                    traces_sample_rate: 0,
                  }
                : null,
              push: process.env.AQAR_PUSH === '1',
            }
          : null
      ),
    },
    plugins: [
      native
        ? [
            frappeui({ frontendRoute: '/m', frappeProxy: false, jinjaBootData: false, buildConfig: false }),
            nativeHtml(),
          ]
        : frappeui({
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
      !native &&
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
    base: native ? '/' : undefined,
    build: {
      outDir: native ? 'dist-native' : undefined,
      emptyOutDir: native ? true : undefined,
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
      // The store build talks to AQAR_API_URL directly, so no proxy there.
      proxy: native ? undefined : {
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
      include: ['src/**/*.test.ts', 'scripts/**/*.test.ts'],
    },
  }
})

/** The web manifest, favicon and iOS web-app tags mean nothing inside the store apps. */
function nativeHtml(): Plugin {
  return {
    name: 'aqar-native-html',
    transformIndexHtml(html) {
      return html
        .replace(/\s*<!--[^>]*-->\s*<link rel="manifest"[^>]*>/, '')
        .replace(/\s*<link rel="(icon|apple-touch-icon)"[^>]*>/g, '')
        .replace(
          /\s*<meta name="(apple-mobile-web-app-capable|mobile-web-app-capable|apple-mobile-web-app-status-bar-style)"[^>]*>/g,
          ''
        )
    },
  }
}
