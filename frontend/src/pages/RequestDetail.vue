<template>
  <main class="mx-auto flex min-h-screen max-w-md flex-col gap-5 p-6">
    <header class="flex flex-col gap-2">
      <RouterLink to="/requests" class="text-sm text-ink-gray-5">→ طلباتي</RouterLink>
      <h1 class="text-xl font-bold text-ink-gray-9">{{ req ? req.summary || describe(req) : 'طلب دوّرلي' }}</h1>
      <span v-if="req" class="w-fit rounded px-1.5 text-sm" :class="STATUS_CLASS[req.status]">{{ req.status_label }}</span>
    </header>

    <p v-if="loading" class="text-ink-gray-5">بنحمّل...</p>
    <ErrorMessage :message="error" />

    <template v-if="req">
      <!-- Back from the checkout: the payment is confirmed by Paymob's webhook, so wait for it. -->
      <p v-if="waitingForPayment" class="rounded-lg bg-surface-gray-1 p-3 text-ink-gray-7">بنأكد الدفع...</p>

      <section v-if="req.status === 'new' && !waitingForPayment" class="flex flex-col gap-2 rounded-lg bg-surface-amber-1 p-3">
        <p class="text-ink-gray-8">
          {{ req.payment?.status === 'failed' ? 'الدفع مكملش.' : 'لسه مدفعتش رسوم الجدية.' }}
          ادفع {{ formatMoney(req.fee_egp) }} ج.م عشان نبدأ ندوّر.
        </p>
        <div class="flex gap-2">
          <Button variant="solid" :loading="busy === 'pay'" @click="pay">ادفع</Button>
          <Button variant="ghost" :loading="busy === 'cancel'" @click="cancel">الغي الطلب</Button>
        </div>
      </section>

      <section v-if="awaitingFirst" class="flex flex-col gap-2 rounded-lg bg-surface-blue-1 p-3 text-ink-gray-8">
        <p>فريقنا بيدوّرلك. هتوصلك أول ترشيحات قبل {{ formatDate(req.sla_due) }}.</p>
        <p class="text-sm text-ink-gray-6">لو موصلكش حاجة لحد كده، فلوسك بترجعلك أوتوماتيك.</p>
        <Button v-if="req.can_extend" variant="subtle" :loading="busy === 'extend'" @click="extend">
          مش مستعجل، خدوا وقت أكتر
        </Button>
      </section>
      <p v-if="req.refund_pending" class="rounded-lg bg-surface-gray-1 p-3 text-ink-gray-7">بنرجعلك الفلوس دلوقتي.</p>
      <p v-if="req.status === 'refunded'" class="rounded-lg bg-surface-gray-1 p-3 text-ink-gray-7">
        رجعنالك {{ formatMoney(req.fee_egp) }} ج.م.
      </p>

      <section class="flex flex-col gap-1 text-sm text-ink-gray-6">
        <p>{{ req.purpose === 'rent' ? 'إيجار' : 'شراء' }} · {{ req.districts.join('، ') }}</p>
        <p v-if="req.budget_max">
          الميزانية: <template v-if="req.budget_min">من {{ formatMoney(req.budget_min) }} </template>لحد {{ formatMoney(req.budget_max) }} ج.م
        </p>
        <p v-if="req.bedrooms_min">{{ req.bedrooms_min }} أوض أو أكتر</p>
        <p v-if="req.move_in_by">النقل قبل {{ req.move_in_by }}</p>
      </section>

      <section v-if="req.suggestions?.length" class="flex flex-col gap-3">
        <h2 class="text-lg font-bold text-ink-gray-9">الترشيحات</h2>
        <article v-for="s in req.suggestions" :key="s.name" class="flex flex-col gap-2 rounded-lg border border-outline-gray-2 p-3">
          <UnitCardItem v-if="s.card" :unit="s.card" :purpose="req.purpose" />
          <p v-else-if="s.unit" class="text-ink-gray-6">الشقة دي مبقتش متاحة.</p>
          <p v-if="s.notes" class="text-sm text-ink-gray-7">{{ s.notes }}</p>
          <div v-if="canRespond(s)" class="flex gap-2">
            <Button variant="solid" :loading="busy === s.name + 'accept'" @click="answer(s, 'accept')">عايز أعاينها</Button>
            <Button variant="subtle" :loading="busy === s.name + 'reject'" @click="answer(s, 'reject')">مش مناسبة</Button>
          </div>
          <p v-else-if="s.status === 'accepted'" class="text-sm text-ink-green-7">هنكلمك نحدد معاد المعاينة.</p>
          <p v-else-if="s.status === 'rejected'" class="text-sm text-ink-gray-5">رفضتها.</p>
        </article>
      </section>
    </template>
  </main>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button, ErrorMessage } from 'frappe-ui'
import UnitCardItem from '@/components/UnitCardItem.vue'
import {
  cancelRequest,
  describe,
  extendRequest,
  formatMoney,
  getRequest,
  openCheckout,
  OPEN_STATUSES,
  payRequest,
  respond,
  STATUS_CLASS,
  waitForCheckout,
  type DawarlyRequest,
  type Suggestion,
} from '@/lib/dawarly'

const props = defineProps<{ name: string }>()
const route = useRoute()
const router = useRouter()
const req = ref<DawarlyRequest | null>(null)
const loading = ref(true)
const error = ref('')
const busy = ref('')
const polls = ref(0)
let timer: number | undefined

const MAX_POLLS = 20
const waitingForPayment = computed(
  () => !!route.query.paid && req.value?.status === 'new' && req.value.payment?.status === 'pending' && polls.value < MAX_POLLS,
)
const awaitingFirst = computed(
  () => !!req.value && ['paid', 'searching'].includes(req.value.status) && !req.value.first_suggestion_at && !req.value.refund_pending,
)

function canRespond(s: Suggestion) {
  return !!req.value && OPEN_STATUSES.includes(req.value.status) && (s.status === 'sent' || s.status === 'viewed')
}

function formatDate(iso: string | null) {
  if (!iso) return ''
  return new Date(iso.replace(' ', 'T')).toLocaleString('ar-EG', { weekday: 'long', hour: 'numeric', minute: '2-digit' })
}

async function load() {
  try {
    req.value = await getRequest(props.name)
    error.value = ''
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'حصلت مشكلة.'
  } finally {
    loading.value = false
  }
  if (waitingForPayment.value) {
    polls.value++
    timer = window.setTimeout(load, 1500)
  }
}

async function run(key: string, fn: () => Promise<DawarlyRequest>) {
  busy.value = key
  error.value = ''
  try {
    req.value = await fn()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'حصلت مشكلة.'
  } finally {
    busy.value = ''
  }
}

async function pay() {
  await run('pay', () => payRequest(props.name))
  if (!req.value || error.value) return
  try {
    openCheckout(await waitForCheckout(req.value), router, load)
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'حصلت مشكلة.'
  }
}

const cancel = () => run('cancel', () => cancelRequest(props.name))
const extend = () => run('extend', () => extendRequest(props.name))
const answer = (s: Suggestion, action: 'accept' | 'reject') => run(s.name + action, () => respond(s.name, action))

onMounted(load)
onBeforeUnmount(() => window.clearTimeout(timer))
</script>
