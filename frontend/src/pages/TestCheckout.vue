<template>
  <main class="mx-auto flex min-h-screen max-w-md flex-col gap-5 p-6">
    <h1 class="text-2xl font-bold text-ink-gray-9">دفع تجريبي</h1>
    <p class="rounded-lg bg-surface-amber-1 p-3 text-sm text-ink-gray-8">
      ده وضع التجربة: مفيش فلوس حقيقية بتتدفع. في التشغيل الحقيقي الصفحة دي بتبقى صفحة Paymob.
    </p>
    <p v-if="state" class="text-lg text-ink-gray-9">المبلغ: {{ formatMoney(state.amount) }} ج.م</p>
    <ErrorMessage :message="error" />
    <div v-if="state?.status === 'pending'" class="grid grid-cols-2 gap-2">
      <Button variant="solid" size="lg" :loading="busy === 'paid'" @click="finish('paid')">ادفع (نجاح)</Button>
      <Button variant="subtle" size="lg" :loading="busy === 'failed'" @click="finish('failed')">ارفض الكارت</Button>
    </div>
    <p v-else-if="state" class="text-ink-gray-6">الدفع ده خلص ({{ state.status }}).</p>
  </main>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Button, ErrorMessage } from 'frappe-ui'
import { formatMoney, paymentStatus, testComplete, type PaymentState } from '@/lib/dawarly'

const props = defineProps<{ payment: string }>()
const router = useRouter()
const state = ref<(PaymentState & { reference_name: string }) | null>(null)
const busy = ref('')
const error = ref('')

onMounted(async () => {
  try {
    state.value = await paymentStatus(props.payment)
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'حصلت مشكلة.'
  }
})

async function finish(outcome: 'paid' | 'failed') {
  busy.value = outcome
  error.value = ''
  try {
    const out = await testComplete(props.payment, outcome)
    // Same landing page Paymob sends the shopper back to.
    router.replace({ name: 'Request', params: { name: out.reference_name }, query: { paid: '1' } })
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'حصلت مشكلة.'
  } finally {
    busy.value = ''
  }
}
</script>
