<template>
  <div class="min-h-screen">
    <!-- Hero: brand, promise, and the search box (voice first). -->
    <section class="hero-bg relative overflow-hidden rounded-b-3xl pb-10 text-white md:rounded-none md:pb-16" style="padding-top: env(safe-area-inset-top)">
      <div class="mx-auto flex max-w-lg flex-col gap-6 px-5 pt-4 md:max-w-2xl md:pt-12">
        <div class="flex items-center justify-between md:hidden">
          <Logo light />
          <RouterLink v-if="session.user" to="/favorites" class="flex h-10 w-10 items-center justify-center rounded-full bg-white/10 text-white" aria-label="المفضلة">
            <Heart class="h-5 w-5" />
          </RouterLink>
          <RouterLink v-else to="/login" class="rounded-full bg-white/10 px-4 py-2 text-small font-semibold text-white">دخول</RouterLink>
        </div>
        <div class="flex flex-col gap-2 md:items-center md:text-center">
          <p v-if="session.user?.full_name" class="text-body text-brand-100">أهلًا {{ firstName }} 👋</p>
          <h1 class="font-display text-hero leading-tight md:text-[44px]">
            شقتك الجاية <br class="md:hidden" />
            <span class="text-accent-300">من غير لف.</span>
          </h1>
          <p class="text-body text-brand-100/90">قول أو اكتب إنت عايز إيه، وكل شقة هتظهرلك مرة واحدة بس.</p>
        </div>
        <SearchBox light />
        <div class="no-scrollbar -mx-5 flex gap-2 overflow-x-auto px-5 md:justify-center">
          <RouterLink
            v-for="c in quick"
            :key="c.label"
            :to="{ name: 'Search', query: c.query }"
            class="inline-flex h-9 shrink-0 items-center gap-1.5 rounded-full bg-white/10 px-4 text-small font-medium text-white ring-1 ring-white/15 backdrop-blur transition hover:bg-white/20"
          >
            <component :is="c.icon" class="h-4 w-4" />{{ c.label }}
          </RouterLink>
        </div>
      </div>
    </section>

    <main class="page md:max-w-5xl">
      <!-- The two other things people come here for. -->
      <section class="mt-5 grid gap-3 md:grid-cols-2">
        <RouterLink to="/sell" class="card group relative flex items-center gap-4 overflow-hidden p-5 transition hover:shadow-float">
          <span class="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-brand-50 text-brand-700"><Mic class="h-7 w-7" /></span>
          <span class="flex flex-1 flex-col gap-0.5">
            <span class="font-display text-lead font-bold text-sand-900">عندك شقة؟ اعرضها في دقيقة</span>
            <span class="text-small text-sand-600">احكي عنها بصوتك، وإحنا نكتب الإعلان.</span>
          </span>
          <ChevronLeft class="h-5 w-5 text-sand-400 transition group-hover:-translate-x-1" />
        </RouterLink>
        <RouterLink :to="session.user ? '/requests' : '/requests/new'" class="card group relative flex items-center gap-4 overflow-hidden p-5 transition hover:shadow-float">
          <span class="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-accent-50 text-accent-600"><Radar class="h-7 w-7" /></span>
          <span class="flex flex-1 flex-col gap-0.5">
            <span class="font-display text-lead font-bold text-sand-900">مش لاقي؟ خلّينا ندوّرلك</span>
            <span class="text-small text-sand-600">قولنا عايز إيه، وفريقنا يبعتلك ترشيحات.</span>
          </span>
          <ChevronLeft class="h-5 w-5 text-sand-400 transition group-hover:-translate-x-1" />
        </RouterLink>
      </section>

      <!-- Newest units -->
      <section v-if="loading || latest.length" class="mt-8 flex flex-col gap-3">
        <div class="flex items-end justify-between">
          <h2 class="section-title">أحدث الشقق</h2>
          <RouterLink to="/search" class="link text-small">شوف الكل</RouterLink>
        </div>
        <div class="no-scrollbar -mx-4 flex snap-x gap-3 overflow-x-auto px-4 pb-2 md:mx-0 md:grid md:grid-cols-3 md:overflow-visible md:px-0">
          <template v-if="loading">
            <Skeleton v-for="i in 3" :key="i" class="h-72 w-72 shrink-0 md:w-auto" />
          </template>
          <UnitCardItem v-for="u in latest" :key="u.name" :unit="u" class="w-72 shrink-0 snap-start md:w-auto" />
        </div>
      </section>

      <!-- Why us -->
      <section class="mt-8 flex flex-col gap-3">
        <h2 class="section-title">ليه {{ appName }}؟</h2>
        <div class="grid gap-3 md:grid-cols-3">
          <div v-for="p in promises" :key="p.title" class="flex gap-3 rounded-2xl bg-white/60 p-4 ring-1 ring-sand-100">
            <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl" :class="p.cls"><component :is="p.icon" class="h-5 w-5" /></span>
            <span class="flex flex-col gap-0.5">
              <span class="font-semibold text-sand-900">{{ p.title }}</span>
              <span class="text-small text-sand-600">{{ p.text }}</span>
            </span>
          </div>
        </div>
      </section>

      <p class="mt-10 text-center text-cap text-sand-400">
        <RouterLink :to="{ name: 'Privacy' }" class="hover:underline">سياسة الخصوصية</RouterLink>
      </p>
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { BedDouble, ChevronLeft, Copy, Heart, KeyRound, Mic, Radar, Sofa, Tag, Users } from 'lucide-vue-next'
import SearchBox from '@/components/SearchBox.vue'
import UnitCardItem from '@/components/UnitCardItem.vue'
import Logo from '@/components/ui/Logo.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import { appName } from '@/lib/app'
import { searchUnits, type UnitCard } from '@/lib/search'
import { session } from '@/lib/session'

const firstName = computed(() => session.user?.full_name.split(' ')[0] ?? '')

const quick = [
  { label: 'للإيجار', icon: KeyRound, query: { purpose: 'rent' } },
  { label: 'للبيع', icon: Tag, query: { purpose: 'sale' } },
  { label: 'مفروشة', icon: Sofa, query: { purpose: 'rent', furnished: '1' } },
  { label: '٣ أوض أو أكتر', icon: BedDouble, query: { bedrooms_min: '3' } },
]

const promises = [
  { title: 'كل شقة مرة واحدة', text: 'لو كذا حد معلن عن نفس الشقة، هتلاقيهم كلهم في مكان واحد.', icon: Copy, cls: 'bg-brand-50 text-brand-700' },
  { title: 'المالك الأول', text: 'بنوريك المالك قبل السمسار لما يكون موجود.', icon: Users, cls: 'bg-blue-50 text-blue-700' },
  { title: 'فريق يدوّرلك', text: 'مش لاقي؟ اطلب دوّرلي وفلوسك ترجع لو مالقيناش.', icon: Radar, cls: 'bg-accent-50 text-accent-600' },
]

const latest = ref<UnitCard[]>([])
const loading = ref(true)

onMounted(async () => {
  try {
    latest.value = (await searchUnits({ sort: 'newest', page_size: 6 })).results
  } catch {
    // The home page works without this strip.
  } finally {
    loading.value = false
  }
})
</script>
