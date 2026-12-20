<template>
  <main class="mx-auto flex min-h-screen max-w-md flex-col gap-6 p-6">
    <header class="flex flex-col gap-2">
      <RouterLink to="/" class="text-sm text-ink-gray-5">→ الرئيسية</RouterLink>
      <h1 class="text-2xl font-bold text-ink-gray-9">طلبات دوّرلي</h1>
    </header>

    <Button variant="solid" size="lg" @click="router.push({ name: 'DawarlyNew' })">طلب جديد</Button>

    <p v-if="loading" class="text-ink-gray-5">بنحمّل...</p>
    <ErrorMessage :message="error" />
    <p v-if="!loading && !error && !rows.length" class="text-ink-gray-5">
      لسه معملتش طلبات. لو ملقتش شقتك في البحث، فريقنا يدوّرلك.
    </p>

    <ul class="flex flex-col gap-3">
      <li v-for="r in rows" :key="r.name">
        <RouterLink
          :to="{ name: 'Request', params: { name: r.name } }"
          class="flex flex-col gap-1 rounded-lg border border-outline-gray-2 p-3"
        >
          <p class="font-medium text-ink-gray-9">{{ r.summary || describe(r) }}</p>
          <div class="flex flex-wrap items-center gap-2 text-sm">
            <span class="rounded px-1.5" :class="STATUS_CLASS[r.status]">{{ r.status_label }}</span>
            <span v-if="r.suggestions_count" class="text-ink-gray-6">{{ r.suggestions_count }} ترشيح</span>
            <span v-if="r.status === 'new'" class="text-ink-amber-7">كمّل الدفع</span>
          </div>
        </RouterLink>
      </li>
    </ul>
  </main>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Button, ErrorMessage } from 'frappe-ui'
import { describe, myRequests, STATUS_CLASS, type DawarlyRequest } from '@/lib/dawarly'

const router = useRouter()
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
