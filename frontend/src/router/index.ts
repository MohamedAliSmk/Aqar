import { createRouter, createWebHistory } from 'vue-router'
import { loadSession } from '@/lib/session'

// Served at /m (see apps/aqar/aqar/hooks.py); /app belongs to Frappe Desk.
const router = createRouter({
  history: createWebHistory('/m'),
  routes: [
    { path: '/', name: 'Home', component: () => import('@/pages/Home.vue') },
    { path: '/login', name: 'Login', component: () => import('@/pages/Login.vue') },
    {
      path: '/account',
      name: 'Account',
      component: () => import('@/pages/Account.vue'),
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

export default router
