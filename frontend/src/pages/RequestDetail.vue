<template>
  <div class="min-h-screen">
    <AppHeader title="طلب دوّرلي" back="/requests" />
    <main class="page flex flex-col gap-4 pt-4">
      <template v-if="loading"><Skeleton class="h-32" /><Skeleton class="h-24" /></template>
      <FormError :message="error" />

      <template v-if="req">
        <!-- Summary -->
        <section class="card card-pad flex flex-col gap-3">
          <div class="flex items-start justify-between gap-3">
            <h1 class="font-display text-h3 text-sand-900">{{ req.summary || describe(req) }}</h1>
            <span class="chip shrink-0" :class="STATUS_CLASS[req.status]">{{ req.status_label }}</span>
          </div>
          <div class="flex flex-wrap gap-2 text-small text-sand-600">
            <span class="inline-flex items-center gap-1 rounded-full bg-sand-50 px-3 py-1"><KeyRound class="h-4 w-4" />{{ req.purpose === 'rent' ? 'إيجار' : 'شراء' }}</span>
            <span class="inline-flex items-center gap-1 rounded-full bg-sand-50 px-3 py-1"><MapPin class="h-4 w-4" />{{ req.districts.join('، ') }}</span>
            <span v-if="req.budget_max" class="inline-flex items-center gap-1 rounded-full bg-sand-50 px-3 py-1">
              <Wallet class="h-4 w-4" /><template v-if="req.budget_min">من {{ formatMoney(req.budget_min) }} </template>لحد {{ formatMoney(req.budget_max) }} ج.م
            </span>
            <span v-if="req.bedrooms_min" class="inline-flex items-center gap-1 rounded-full bg-sand-50 px-3 py-1"><BedDouble class="h-4 w-4" />{{ req.bedrooms_min }}+ أوض</span>
            <span v-if="req.move_in_by" class="inline-flex items-center gap-1 rounded-full bg-sand-50 px-3 py-1"><CalendarDays class="h-4 w-4" />قبل {{ req.move_in_by }}</span>
          </div>
          <!-- Progress through the request's life (PRD FR-3 statuses) -->
          <ol v-if="stage >= 0" class="mt-1 flex items-center gap-1" aria-label="مراحل الطلب">
            <li v-for="(s, i) in STAGES" :key="s" class="flex flex-1 flex-col gap-1.5">
              <span class="h-1.5 rounded-full" :class="i <= stage ? 'bg-brand-600' : 'bg-sand-100'" />
              <span class="text-[11px] font-medium" :class="i <= stage ? 'text-sand-800' : 'text-sand-400'">{{ s }}</span>
            </li>
          </ol>
        </section>

        <!-- Back from the checkout: the payment is confirmed by Paymob's webhook, so wait for it. -->
        <p v-if="waitingForPayment" class="notice notice-neutral"><Spinner class="h-4 w-4" />بنأكد الدفع...</p>

        <section v-if="req.status === 'new' && !waitingForPayment" class="card card-pad flex flex-col gap-3 ring-2 ring-accent-200">
          <p class="flex items-start gap-2 text-sand-800">
            <CreditCard class="mt-0.5 h-5 w-5 shrink-0 text-accent-600" />
            <span>
              {{ req.payment?.status === 'failed' ? 'الدفع مكملش.' : 'لسه مدفعتش رسوم الجدية.' }}
              ادفع {{ formatMoney(req.fee_egp) }} ج.م عشان نبدأ ندوّر.
            </span>
          </p>
          <div class="flex gap-2">
            <UiButton variant="accent" class="flex-1" :loading="busy === 'pay'" @click="pay">ادفع {{ formatMoney(req.fee_egp) }} ج.م</UiButton>
            <UiButton variant="ghost" :loading="busy === 'cancel'" @click="cancel">الغي الطلب</UiButton>
          </div>
        </section>

        <section v-if="awaitingFirst" class="card card-pad flex flex-col gap-3">
          <div class="flex items-start gap-3">
            <span class="relative flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-blue-50 text-blue-700">
              <span class="absolute inset-0 animate-ping rounded-full bg-blue-100 opacity-50" />
              <Radar class="relative h-6 w-6" />
            </span>
            <div class="flex flex-col gap-1">
              <p class="font-semibold text-sand-900">فريقنا بيدوّرلك</p>
              <p class="text-small text-sand-600">هتوصلك أول ترشيحات قبل {{ formatDate(req.sla_due) }}.</p>
              <p class="text-cap text-sand-500">لو موصلكش حاجة لحد كده، فلوسك بترجعلك أوتوماتيك.</p>
            </div>
          </div>
          <UiButton v-if="req.can_extend" variant="outline" size="sm" :loading="busy === 'extend'" @click="extend">مش مستعجل، خدوا وقت أكتر</UiButton>
        </section>
        <p v-if="req.refund_pending" class="notice notice-neutral"><Undo2 class="h-4 w-4" />بنرجعلك الفلوس دلوقتي.</p>
        <p v-if="req.status === 'refunded'" class="notice notice-neutral"><Undo2 class="h-4 w-4" />رجعنالك {{ formatMoney(req.fee_egp) }} ج.م.</p>

        <section v-if="req.suggestions?.length" class="flex flex-col gap-3">
          <h2 class="section-title">الترشيحات <span class="text-small font-normal text-sand-500">({{ formatNumber(req.suggestions.length) }})</span></h2>
          <article v-for="s in req.suggestions" :key="s.name" class="card flex flex-col gap-3 p-3">
            <UnitCardItem v-if="s.card" :unit="s.card" :purpose="req.purpose" layout="row" class="!p-0 !shadow-none !ring-0" />
            <p v-else-if="s.unit" class="notice notice-neutral">الشقة دي مبقتش متاحة.</p>
            <p v-if="s.notes" class="flex gap-2 rounded-xl bg-sand-50 p-3 text-small text-sand-700">
              <MessageSquareText class="mt-0.5 h-4 w-4 shrink-0 text-brand-600" />{{ s.notes }}
            </p>
            <div v-if="canRespond(s)" class="grid grid-cols-2 gap-2">
              <UiButton :loading="busy === s.name + 'accept'" @click="answer(s, 'accept')"><CalendarCheck class="h-4 w-4" />عايز أعاينها</UiButton>
              <UiButton variant="outline" :loading="busy === s.name + 'reject'" @click="answer(s, 'reject')">مش مناسبة</UiButton>
            </div>
            <p v-else-if="s.status === 'accepted'" class="notice notice-success py-2.5"><CircleCheck class="h-4 w-4" />هنكلمك نحدد معاد المعاينة.</p>
            <p v-else-if="s.status === 'rejected'" class="text-small text-sand-500">رفضتها.</p>
          </article>
        </section>
      </template>
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  BedDouble,
  CalendarCheck,
  CalendarDays,
  CircleCheck,
  CreditCard,
  KeyRound,
  MapPin,
  MessageSquareText,
  Radar,
  Undo2,
  Wallet,
} from 'lucide-vue-next'
import AppHeader from '@/components/ui/AppHeader.vue'
import FormError from '@/components/ui/FormError.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import Spinner from '@/components/ui/Spinner.vue'
import UiButton from '@/components/ui/UiButton.vue'
import { formatNumber } from '@/lib/search'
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

// Progress bar stages; closed_lost / refunded show no bar.
const STAGES = ['اتدفع', 'بندوّر', 'ترشيحات', 'معاينة', 'اتقفلت']
const STAGE_OF: Partial<Record<string, number>> = { paid: 0, searching: 1, shortlisted: 2, viewing: 3, closed_won: 4 }
const stage = computed(() => STAGE_OF[req.value?.status ?? ''] ?? -1)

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
