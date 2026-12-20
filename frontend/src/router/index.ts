import { createRouter, createWebHistory } from 'vue-router'
import { loadSession } from '@/lib/session'
import { isNativeBuild } from '@/lib/native'

// Served at /m (see apps/aqar/aqar/hooks.py); /app belongs to Frappe Desk.
// The store apps serve the bundle from the device at '/'.
const router = createRouter({
  history: createWebHistory(isNativeBuild ? '/' : '/m'),
  // Back keeps the old scroll position; a new page starts at the top.
  scrollBehavior: (to, from, saved) => saved ?? (to.path === from.path ? undefined : { top: 0 }),
  routes: [
    { path: '/', name: 'Home', component: () => import('@/pages/Home.vue'), meta: { nav: true } },
    { path: '/search', name: 'Search', component: () => import('@/pages/Search.vue'), meta: { nav: true } },
    {
      path: '/unit/:name',
      name: 'Unit',
      component: () => import('@/pages/Unit.vue'),
      props: true,
    },
    {
      path: '/favorites',
      name: 'Favorites',
      component: () => import('@/pages/Favorites.vue'),
      meta: { requiresAuth: true, nav: true },
    },
    { path: '/privacy', name: 'Privacy', component: () => import('@/pages/Privacy.vue') },
    { path: '/login', name: 'Login', component: () => import('@/pages/Login.vue') },
    {
      path: '/account',
      name: 'Account',
      component: () => import('@/pages/Account.vue'),
      meta: { requiresAuth: true, nav: true },
    },
    {
      path: '/sell',
      name: 'NewListing',
      component: () => import('@/pages/NewListing.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/sell/:listing',
      name: 'ReviewListing',
      component: () => import('@/pages/ReviewListing.vue'),
      props: true,
      meta: { requiresAuth: true },
    },
    {
      path: '/my-listings',
      name: 'MyListings',
      component: () => import('@/pages/MyListings.vue'),
      meta: { requiresAuth: true, nav: true },
    },
    {
      path: '/requests',
      name: 'MyRequests',
      component: () => import('@/pages/MyRequests.vue'),
      meta: { requiresAuth: true, nav: true },
    },
    {
      path: '/requests/new',
      name: 'DawarlyNew',
      component: () => import('@/pages/DawarlyNew.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/requests/:name',
      name: 'Request',
      component: () => import('@/pages/RequestDetail.vue'),
      props: true,
      meta: { requiresAuth: true },
    },
    {
      path: '/pay/test/:payment',
      name: 'TestCheckout',
      component: () => import('@/pages/TestCheckout.vue'),
      props: true,
      meta: { requiresAuth: true },
    },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

router.beforeEach(async (to) => {
  const user = await loadSession()
  if (to.meta.requiresAuth && !user) {
    return { name: 'Login', query: { next: to.fullPath } }
  }
  if (to.name === 'Login' && user) return { name: 'Account' }
})

// After a deploy, a tab opened on the old version asks for page chunks that no
// longer exist. Load the page fresh instead of showing a dead screen.
router.onError((error, to) => {
  const msg = String((error as Error)?.message ?? error)
  if (/dynamically imported module|Importing a module script failed|Failed to fetch/.test(msg)) {
    window.location.assign(router.resolve(to).href)
  }
})

export default router
