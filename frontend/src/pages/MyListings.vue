<template>
  <main class="mx-auto flex min-h-screen max-w-md flex-col gap-6 p-6">
    <header class="flex flex-col gap-2">
      <RouterLink to="/" class="text-sm text-ink-gray-5">→ الرئيسية</RouterLink>
      <h1 class="text-2xl font-bold text-ink-gray-9">إعلاناتي</h1>
    </header>

    <p v-if="route.query.published" class="rounded-lg bg-surface-green-2 p-3 text-ink-green-7">
      إعلانك اتنشر! هيفضل ظاهر 30 يوم.
    </p>
    <p v-if="route.query.review" class="rounded-lg bg-surface-amber-1 p-3 text-ink-gray-8">
      إعلانك وصلنا. شكله شبه شقة منشورة قبل كده، ففريقنا هيراجعه الأول وبعدين يظهر.
    </p>

    <Button variant="solid" size="lg" @click="router.push('/sell')">اعرض شقة جديدة</Button>

    <p v-if="loading" class="text-ink-gray-5">بنحمّل...</p>
    <ErrorMessage :message="error" />
    <p v-if="!loading && !error && !rows.length" class="text-ink-gray-5">لسه معندكش إعلانات.</p>

    <ul class="flex flex-col gap-3">
      <li v-for="r in rows" :key="r.name" class="flex gap-3 rounded-lg border border-outline-gray-2 p-3">
        <img v-if="r.cover" :src="r.cover" class="h-20 w-20 rounded object-cover" alt="" />
        <div v-else class="h-20 w-20 rounded bg-surface-gray-2" />
        <div class="flex min-w-0 flex-1 flex-col gap-1">
          <p class="truncate font-medium text-ink-gray-9">{{ r.title || 'مسودة' }}</p>
          <p class="text-sm text-ink-gray-6">
            <template v-if="r.price_egp">{{ formatPrice(r.price_egp) }} ج.م{{ r.payment === 'monthly' ? ' / شهر' : '' }}</template>
            <template v-if="r.district"> · {{ r.district }}</template>
          </p>
          <div class="flex items-center gap-2 text-sm">
            <span class="rounded px-1.5" :class="STATUS[r.status].cls">{{ STATUS[r.status].label }}</span>
            <RouterLink
              v-if="r.status === 'draft'"
              :to="{ name: 'ReviewListing', params: { listing: r.name } }"
              class="text-ink-gray-7 underline"
            >
              كمّل
            </RouterLink>
          </div>
        </div>
      </li>
    </ul>
  </main>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button, ErrorMessage } from 'frappe-ui'
import { ApiError } from '@/lib/api'
import { myListings, type MyListing } from '@/lib/listing'

const route = useRoute()
const router = useRouter()
const rows = ref<MyListing[]>([])
const loading = ref(true)
const error = ref('')

const STATUS: Record<MyListing['status'], { label: string; cls: string }> = {
  draft: { label: 'مسودة', cls: 'bg-surface-gray-2 text-ink-gray-6' },
  review: { label: 'قيد المراجعة', cls: 'bg-surface-amber-2 text-ink-amber-3' },
  active: { label: 'منشور', cls: 'bg-surface-green-2 text-ink-green-7' },
  expired: { label: 'منتهي', cls: 'bg-surface-gray-2 text-ink-gray-6' },
  removed: { label: 'متشال', cls: 'bg-surface-red-2 text-ink-red-4' },
}

const formatPrice = (n: number) => new Intl.NumberFormat('ar-EG').format(n)

onMounted(async () => {
  try {
    rows.value = await myListings()
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'حصلت مشكلة.'
  } finally {
    loading.value = false
  }
})
</script>
