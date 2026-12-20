/// <reference lib="webworker" />
// Service worker for the app at /m. Built by vite-plugin-pwa (injectManifest)
// into apps/aqar/aqar/public/frontend/sw.js and served at /m/sw.js by aqar.pwa.
import { clientsClaim } from 'workbox-core'
import { cleanupOutdatedCaches, precacheAndRoute } from 'workbox-precaching'
import { NavigationRoute, registerRoute } from 'workbox-routing'
import { CacheFirst, NetworkFirst, StaleWhileRevalidate } from 'workbox-strategies'
import { ExpirationPlugin } from 'workbox-expiration'
import type { WorkboxPlugin } from 'workbox-core/types'

declare let self: ServiceWorkerGlobalScope

// JS, CSS, fonts and icons of this build (hashed file names).
precacheAndRoute(self.__WB_MANIFEST)
cleanupOutdatedCaches()

// The new worker waits until the app asks it to take over (the "حدّث" banner),
// so a user filling a listing is never switched to new code mid-way.
self.addEventListener('message', (event) => {
  if (event.data?.type === 'SKIP_WAITING') self.skipWaiting()
})
clientsClaim()

// App shell: /m is rendered by Frappe (it carries the CSRF token), so it can't be
// precached. Network first; offline, any /m/... route gets the last shell we saw
// and Vue Router takes it from there. All routes share one cache entry.
const SHELL_KEY = '/m/'
const oneShell: WorkboxPlugin = {
  cacheKeyWillBeUsed: async () => SHELL_KEY,
}
registerRoute(
  new NavigationRoute(
    new NetworkFirst({ cacheName: 'aqar-shell', networkTimeoutSeconds: 5, plugins: [oneShell] }),
    {
      allowlist: [/^\/m(\/|$)/],
      // Payment pages must always come from the network.
      denylist: [/^\/m\/pay\//, /^\/m\/sw\.js$/, /^\/m\/manifest\.webmanifest$/],
    },
  ),
)

// Listing photos (Frappe files or the R2 CDN): they never change once uploaded.
registerRoute(
  ({ request, url }) =>
    request.destination === 'image' && (url.pathname.startsWith('/files/') || url.origin !== self.location.origin) &&
    !url.hostname.endsWith('tile.openstreetmap.org'),
  new CacheFirst({
    cacheName: 'aqar-photos',
    plugins: [new ExpirationPlugin({ maxEntries: 300, maxAgeSeconds: 30 * 24 * 3600, purgeOnQuotaError: true })],
  }),
)

// Map tiles: show the cached tile at once, refresh it in the background.
registerRoute(
  ({ url }) => url.hostname.endsWith('tile.openstreetmap.org'),
  new StaleWhileRevalidate({
    cacheName: 'aqar-map-tiles',
    plugins: [new ExpirationPlugin({ maxEntries: 400, maxAgeSeconds: 7 * 24 * 3600, purgeOnQuotaError: true })],
  }),
)

// Everything else (/api/*, socket.io, uploads) goes straight to the network.
