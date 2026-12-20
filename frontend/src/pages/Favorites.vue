<template>
  <div class="min-h-screen">
    <AppHeader title="المفضلة" back="/account" wide />
    <main class="page-wide flex flex-col gap-4 pt-4">
      <div v-if="loading" class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Skeleton v-for="i in 3" :key="i" class="h-80" />
      </div>
      <FormError :message="error" />
      <EmptyState
        v-if="!loading && !error && !results.length"
        :icon="Heart"
        title="لسه محفظتش شقق"
        text="دوس «احفظ» في صفحة أي شقة عشان ترجعلها بسهولة."
      >
        <UiButton variant="soft" to="/search">دوّر على شقة</UiButton>
      </EmptyState>
      <ul class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <li v-for="u in results" :key="u.name"><UnitCardItem :unit="u" /></li>
      </ul>
      <p v-if="unavailable" class="notice notice-neutral">
        <Info class="mt-0.5 h-4 w-4 shrink-0" />
        {{ formatNumber(unavailable) }} شقة من المفضلة مبقتش متاحة (اتأجرت أو اتباعت).
      </p>
    </main>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Heart, Info } from 'lucide-vue-next'
import AppHeader from '@/components/ui/AppHeader.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import FormError from '@/components/ui/FormError.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import UiButton from '@/components/ui/UiButton.vue'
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
