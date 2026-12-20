<template>
  <main class="mx-auto flex min-h-screen max-w-md flex-col gap-4 p-6">
    <header class="flex flex-col gap-2">
      <RouterLink to="/" class="text-sm text-ink-gray-5">→ الرئيسية</RouterLink>
      <h1 class="text-2xl font-bold text-ink-gray-9">المفضلة</h1>
    </header>
    <p v-if="loading" class="text-ink-gray-5">بنحمّل...</p>
    <ErrorMessage :message="error" />
    <p v-if="!loading && !error && !results.length" class="text-ink-gray-5">
      لسه محفظتش شقق. دوس "احفظ" في صفحة أي شقة.
    </p>
    <ul class="flex flex-col gap-2">
      <li v-for="u in results" :key="u.name"><UnitCardItem :unit="u" /></li>
    </ul>
    <p v-if="unavailable" class="text-sm text-ink-gray-5">
      {{ formatNumber(unavailable) }} شقة من المفضلة مبقتش متاحة (اتأجرت أو اتباعت).
    </p>
  </main>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ErrorMessage } from 'frappe-ui'
import UnitCardItem from '@/components/UnitCardItem.vue'
import { ApiError } from '@/lib/api'
import { formatNumber, myFavorites, type UnitCard } from '@/lib/search'

const results = ref<UnitCard[]>([])
const unavailable = ref(0)
const loading = ref(true)
const error = ref('')

onMounted(async () => {
  try {
    const res = await myFavorites()
    results.value = res.results
    unavailable.value = res.unavailable.length
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'حصلت مشكلة.'
  } finally {
    loading.value = false
  }
})
</script>
