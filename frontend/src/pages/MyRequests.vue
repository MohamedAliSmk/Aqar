<template>
  <div class="min-h-screen">
    <AppHeader title="طلبات دوّرلي" back="/">
      <template #actions>
        <UiButton size="sm" variant="accent" :to="{ name: 'DawarlyNew' }"><Plus class="h-4 w-4" />طلب جديد</UiButton>
      </template>
    </AppHeader>
    <main class="page flex flex-col gap-3 pt-4">
      <template v-if="loading"><Skeleton v-for="i in 2" :key="i" class="h-24" /></template>
      <FormError :message="error" />
      <EmptyState
        v-if="!loading && !error && !rows.length"
        :icon="Radar"
        tone="accent"
        title="لسه معملتش طلبات"
        text="لو ملقتش شقتك في البحث، قولنا عايز إيه وفريقنا يدوّرلك."
      >
        <UiButton variant="accent" :to="{ name: 'DawarlyNew' }">اطلب دوّرلي</UiButton>
      </EmptyState>

      <RouterLink
        v-for="r in rows"
        :key="r.name"
        :to="{ name: 'Request', params: { name: r.name } }"
        class="card group flex items-center gap-3 p-4 transition hover:shadow-float"
      >
        <span class="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-accent-50 text-accent-600"><Radar class="h-6 w-6" /></span>
        <span class="flex min-w-0 flex-1 flex-col gap-1.5">
          <span class="line-clamp-2 font-semibold text-sand-900">{{ r.summary || describe(r) }}</span>
          <span class="flex flex-wrap items-center gap-2">
            <span class="chip" :class="STATUS_CLASS[r.status]">{{ r.status_label }}</span>
            <span v-if="r.suggestions_count" class="chip chip-brand"><Sparkles class="h-3.5 w-3.5" />{{ formatNumber(r.suggestions_count) }} ترشيح</span>
            <span v-if="r.status === 'new'" class="text-cap font-semibold text-accent-600">كمّل الدفع</span>
          </span>
        </span>
        <ChevronLeft class="h-5 w-5 shrink-0 text-sand-300 transition group-hover:-translate-x-1" />
      </RouterLink>
    </main>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ChevronLeft, Plus, Radar, Sparkles } from 'lucide-vue-next'
import AppHeader from '@/components/ui/AppHeader.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import FormError from '@/components/ui/FormError.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import UiButton from '@/components/ui/UiButton.vue'
import { formatNumber } from '@/lib/search'
import { describe, myRequests, STATUS_CLASS, type DawarlyRequest } from '@/lib/dawarly'

const rows = ref<DawarlyRequest[]>([])
const loading = ref(true)
const error = ref('')

onMounted(async () => {
  try {
    rows.value = (await myRequests()).requests
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'حصلت مشكلة.'
  } finally {
    loading.value = false
  }
})
</script>
