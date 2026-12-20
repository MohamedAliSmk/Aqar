import { createRouter, createWebHistory } from 'vue-router'

// Served at /m (see apps/aqar/aqar/hooks.py); /app belongs to Frappe Desk.
const router = createRouter({
  history: createWebHistory('/m'),
  routes: [
    { path: '/', name: 'Home', component: () => import('@/pages/Home.vue') },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

export default router
