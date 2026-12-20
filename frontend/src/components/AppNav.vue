<template>
  <!-- Desktop: a top bar on every page. -->
  <nav class="hidden border-b border-sand-100 bg-white md:block" aria-label="القائمة">
    <div class="mx-auto flex h-16 max-w-5xl items-center gap-6 px-4">
      <RouterLink to="/" aria-label="الرئيسية"><Logo size="sm" /></RouterLink>
      <div class="flex flex-1 items-center gap-1">
        <RouterLink
          v-for="t in desktopTabs"
          :key="t.key"
          :to="t.to"
          class="rounded-lg px-3 py-2 text-small font-medium transition"
          :class="active === t.key ? 'bg-brand-50 text-brand-800' : 'text-sand-600 hover:bg-sand-50 hover:text-sand-900'"
        >
          {{ t.label }}
        </RouterLink>
      </div>
      <RouterLink :to="session.user ? '/account' : '/login'" class="flex items-center gap-2 text-small font-medium text-sand-700 hover:text-sand-900">
        <span class="flex h-8 w-8 items-center justify-center rounded-full bg-sand-100 text-sand-700"><User class="h-4 w-4" /></span>
        {{ session.user ? session.user.full_name || 'حسابي' : 'دخول' }}
      </RouterLink>
      <RouterLink to="/sell" class="btn btn-sm btn-primary"><Plus class="h-4 w-4" />اعرض شقتك</RouterLink>
    </div>
  </nav>

  <!-- Phones: bottom tab bar on the main screens. -->
  <nav
    v-if="showBottom"
    class="fixed inset-x-0 bottom-0 z-40 border-t border-sand-100 bg-white/95 backdrop-blur-md md:hidden"
    style="padding-bottom: env(safe-area-inset-bottom)"
    aria-label="القائمة"
  >
    <div class="mx-auto grid h-16 max-w-lg grid-cols-5 items-center">
      <template v-for="t in tabs" :key="t.key">
        <RouterLink v-if="t.key === 'sell'" :to="t.to" class="flex flex-col items-center" aria-label="اعرض شقتك">
          <span class="-mt-7 flex h-14 w-14 items-center justify-center rounded-full bg-brand-700 text-white shadow-brand ring-4 ring-white">
            <Plus class="h-7 w-7" />
          </span>
          <span class="mt-0.5 text-[11px] font-semibold text-brand-800">{{ t.label }}</span>
        </RouterLink>
        <RouterLink
          v-else
          :to="t.to"
          class="flex flex-col items-center gap-0.5 py-1 text-[11px] font-medium transition"
          :class="active === t.key ? 'text-brand-700' : 'text-sand-500'"
          :aria-current="active === t.key ? 'page' : undefined"
        >
          <span class="flex h-7 w-12 items-center justify-center rounded-full transition" :class="active === t.key ? 'bg-brand-50' : ''">
            <component :is="t.icon" class="h-[22px] w-[22px]" :stroke-width="active === t.key ? 2.2 : 1.8" />
          </span>
          {{ t.label }}
        </RouterLink>
      </template>
    </div>
  </nav>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { House, Plus, Radar, Search, User } from 'lucide-vue-next'
import Logo from '@/components/ui/Logo.vue'
import { session } from '@/lib/session'

const route = useRoute()

const GROUPS: Record<string, string> = {
  Home: 'home',
  Search: 'search',
  Unit: 'search',
  MyRequests: 'requests',
  Request: 'requests',
  DawarlyNew: 'requests',
  Account: 'account',
  Favorites: 'account',
  MyListings: 'account',
  Login: 'account',
  NewListing: 'sell',
  ReviewListing: 'sell',
}
const active = computed(() => GROUPS[String(route.name ?? '')] ?? '')
const showBottom = computed(() => !!route.meta.nav)

const tabs = computed(() => [
  { key: 'home', label: 'الرئيسية', icon: House, to: '/' },
  { key: 'search', label: 'دوّر', icon: Search, to: '/search' },
  { key: 'sell', label: 'اعرض شقتك', icon: Plus, to: '/sell' },
  { key: 'requests', label: 'دوّرلي', icon: Radar, to: session.user ? '/requests' : '/requests/new' },
  { key: 'account', label: session.user ? 'حسابي' : 'دخول', icon: User, to: session.user ? '/account' : '/login' },
])
const desktopTabs = computed(() => [
  { key: 'home', label: 'الرئيسية', to: '/' },
  { key: 'search', label: 'دوّر على شقة', to: '/search' },
  { key: 'requests', label: 'دوّرلي', to: session.user ? '/requests' : '/requests/new' },
  ...(session.user ? [{ key: 'account', label: 'المفضلة', to: '/favorites' }] : []),
])
</script>
