<template>
  <div class="min-h-screen">
    <AppHeader title="دفع تجريبي" :back="false" />
    <main class="page flex flex-col gap-4 pt-4">
      <p class="notice notice-warn">
        <FlaskConical class="mt-0.5 h-5 w-5 shrink-0" />
        <span>ده وضع التجربة: مفيش فلوس حقيقية بتتدفع. في التشغيل الحقيقي الصفحة دي بتبقى صفحة Paymob.</span>
      </p>
      <section v-if="state" class="card flex flex-col items-center gap-2 p-8 text-center">
        <span class="flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-50 text-brand-700"><CreditCard class="h-7 w-7" /></span>
        <p class="text-small text-sand-500">المبلغ</p>
        <p class="font-display text-hero text-sand-900">{{ formatMoney(state.amount) }} <span class="text-h3">ج.م</span></p>
      </section>
      <FormError :message="error" />
      <div v-if="state?.status === 'pending'" class="grid grid-cols-2 gap-2">
        <UiButton size="lg" :loading="busy === 'paid'" @click="finish('paid')">ادفع (نجاح)</UiButton>
        <UiButton variant="danger-soft" size="lg" :loading="busy === 'failed'" @click="finish('failed')">ارفض الكارت</UiButton>
      </div>
      <p v-else-if="state" class="notice notice-neutral">الدفع ده خلص ({{ state.status }}).</p>
    </main>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { CreditCard, FlaskConical } from 'lucide-vue-next'
import AppHeader from '@/components/ui/AppHeader.vue'
import FormError from '@/components/ui/FormError.vue'
import UiButton from '@/components/ui/UiButton.vue'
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
