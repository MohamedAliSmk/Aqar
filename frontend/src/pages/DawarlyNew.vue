<template>
  <div class="min-h-screen">
    <AppHeader title="دوّرلي" back="/" />
    <main class="page flex flex-col gap-5 pt-4">
      <!-- What دوّرلي is, in one glance -->
      <section class="relative overflow-hidden rounded-3xl bg-accent-500 p-5 text-white shadow-accent">
        <Radar class="absolute -bottom-6 -start-6 h-32 w-32 text-white/15" stroke-width="1.2" />
        <div class="relative flex flex-col gap-2">
          <h2 class="font-display text-h2">قولنا بتدور على إيه</h2>
          <p class="text-small text-white/90">فريقنا يدوّرلك ويبعتلك ترشيحات هنا وعلى واتساب.</p>
          <ul class="mt-1 flex flex-col gap-1.5 text-small">
            <li class="flex items-center gap-2"><CircleCheck class="h-4 w-4" />ترشيحات خلال {{ formatNumber(slaHours) }} ساعة</li>
            <li class="flex items-center gap-2"><CircleCheck class="h-4 w-4" />فلوسك ترجع لو مبعتناش حاجة</li>
          </ul>
        </div>
      </section>

      <!-- Voice or text fills the form -->
      <section class="card card-pad flex flex-col gap-3">
        <p class="field-label">قول أو اكتب طلبك، وإحنا نملا الفورم</p>
        <div class="flex items-center gap-2">
          <input
            v-model="text"
            class="input min-w-0 flex-1"
            placeholder="عايز شقة 3 أوض في التجمع تحت 15 ألف، أنقل أول الشهر"
            :disabled="parsing || rec.recording.value"
            @keydown.enter.prevent="understand()"
          />
          <MicButton
            v-if="rec.supported"
            :recording="rec.recording.value"
            label="سجّل طلبك"
            :disabled="parsing"
            @click="rec.recording.value ? rec.stop() : rec.start()"
          />
        </div>
        <UiButton variant="soft" :loading="parsing" :disabled="!text.trim() || rec.recording.value" @click="understand()">
          <template #icon><Sparkles class="h-4 w-4" /></template>
          املا الفورم من كلامي
        </UiButton>
        <p v-if="rec.recording.value" class="flex items-center gap-2 text-small text-accent-700">
          <span class="h-2 w-2 animate-pulse rounded-full bg-accent-500" />بنسمعك... ({{ formatSeconds(rec.seconds.value) }})
        </p>
        <p v-else-if="parsing" class="text-small text-sand-600">بنفهم طلبك...</p>
        <p v-else-if="filled" class="notice notice-success py-2.5"><Check class="h-4 w-4" />ملينا الفورم من كلامك. راجعه تحت.</p>
        <FormError :message="parseError || rec.error.value" />
      </section>

      <form class="card card-pad flex flex-col gap-5" @submit.prevent="submit">
        <div class="segmented w-full">
          <button v-for="p in purposes" :key="p.value" type="button" class="h-11 text-body" :aria-pressed="form.purpose === p.value" @click="form.purpose = p.value">
            {{ p.label }}
          </button>
        </div>
        <div class="field">
          <label for="districts" class="field-label">المنطقة</label>
          <input id="districts" v-model="districts" class="input" placeholder="التجمع الخامس، الرحاب" />
          <span class="field-hint">افصل بفاصلة لو أكتر من منطقة.</span>
        </div>
        <div class="grid grid-cols-2 gap-3">
          <div class="field">
            <label for="bmin" class="field-label">أقل ميزانية</label>
            <input id="bmin" v-model="form.budget_min" class="input" type="number" inputmode="numeric" dir="ltr" placeholder="اختياري" />
          </div>
          <div class="field">
            <label for="bmax" class="field-label">{{ form.purpose === 'rent' ? 'أقصى إيجار في الشهر' : 'أقصى سعر' }}</label>
            <input id="bmax" v-model="form.budget_max" class="input" type="number" inputmode="numeric" dir="ltr" />
          </div>
        </div>
        <div class="field">
          <span class="field-label">عدد الأوض</span>
          <div class="flex flex-wrap gap-2">
            <button
              v-for="o in roomOptions"
              :key="o.value"
              type="button"
              class="toggle-pill min-w-12 justify-center"
              :aria-pressed="form.bedrooms_min === o.value"
              @click="form.bedrooms_min = o.value"
            >
              {{ o.label }}
            </button>
          </div>
        </div>
        <div class="field">
          <label for="move" class="field-label">عايز تنقل قبل</label>
          <input id="move" v-model="form.move_in_by" class="input" type="date" :min="todayIso" />
          <span class="field-hint">اختياري.</span>
        </div>

        <section class="flex gap-3 rounded-2xl bg-sand-50 p-4 ring-1 ring-sand-100">
          <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white text-brand-700 shadow-card"><ShieldCheck class="h-5 w-5" /></span>
          <div class="flex flex-col gap-1 text-small text-sand-600">
            <p class="font-display text-body font-bold text-sand-900">رسوم جدية {{ formatMoney(fee) }} ج.م</p>
            <p>بتتخصم من العمولة لو قفلنا الصفقة.</p>
            <p>لو مبعتناش ترشيحات خلال {{ formatNumber(slaHours) }} ساعة، فلوسك بترجعلك أوتوماتيك.</p>
          </div>
        </section>

        <FormError :message="error" />
        <UiButton type="submit" variant="accent" size="lg" block :loading="busy" :disabled="!canSubmit">
          <template #icon><CreditCard class="h-5 w-5" /></template>
          ادفع {{ formatMoney(fee) }} ج.م وابدأ
        </UiButton>
      </form>
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Check, CircleCheck, CreditCard, Radar, ShieldCheck, Sparkles } from 'lucide-vue-next'
import AppHeader from '@/components/ui/AppHeader.vue'
import FormError from '@/components/ui/FormError.vue'
import MicButton from '@/components/ui/MicButton.vue'
import UiButton from '@/components/ui/UiButton.vue'
import { createRequest, formatMoney, requestInfo, openCheckout, waitForCheckout, type RequestForm } from '@/lib/dawarly'
import { uploadMedia, type Purpose } from '@/lib/listing'
import { formatSeconds, useRecorder } from '@/lib/recorder'
import { formatNumber, parseQuery, type ParsedFilters } from '@/lib/search'

const route = useRoute()
const router = useRouter()
const rec = useRecorder()

const fee = ref(150)
const slaHours = ref(48)
requestInfo()
  .then((i) => {
    fee.value = i.fee_egp
    slaHours.value = i.sla_hours
  })
  .catch(() => {})
const purposes: { label: string; value: Purpose }[] = [
  { label: 'إيجار', value: 'rent' },
  { label: 'شراء', value: 'sale' },
]
const roomOptions = [{ label: 'أي عدد', value: '' }, ...[1, 2, 3, 4, 5].map((n) => ({ label: `${formatNumber(n)}+`, value: String(n) }))]
const todayIso = new Date().toISOString().slice(0, 10)
const MAX_VOICE_SECONDS = 60

const q = route.query
const str = (v: unknown) => (typeof v === 'string' ? v : '')
const form = reactive({
  purpose: (str(q.purpose) === 'sale' ? 'sale' : 'rent') as Purpose,
  budget_min: str(q.price_min),
  budget_max: str(q.price_max),
  bedrooms_min: str(q.bedrooms_min),
  move_in_by: '',
})
const districts = ref(str(q.districts).split(',').filter(Boolean).join('، '))

const text = ref(str(q.q))
const rawText = ref('')
const summary = ref('')
const audioUrl = ref<string | undefined>()
const parsing = ref(false)
const filled = ref(false)
const parseError = ref('')
const busy = ref(false)
const error = ref('')

const districtList = computed(() =>
  districts.value
    .split(/[,،]/)
    .map((d) => d.trim())
    .filter(Boolean),
)
const canSubmit = computed(() => districtList.value.length > 0 && Number(form.budget_max) > 0 && !parsing.value)

function fill(f: ParsedFilters) {
  if (f.purpose) form.purpose = f.purpose
  if (f.districts?.length) districts.value = f.districts.join('، ')
  if (f.price_max) form.budget_max = String(f.price_max)
  if (f.price_min) form.budget_min = String(f.price_min)
  if (f.bedrooms_min) form.bedrooms_min = String(f.bedrooms_min)
  if (f.summary) summary.value = f.summary
  filled.value = true
}

async function understand(audio?: Blob) {
  parsing.value = true
  parseError.value = ''
  filled.value = false
  try {
    if (audio) audioUrl.value = await uploadMedia(audio, 'audio', 'dawarly.webm')
    else audioUrl.value = undefined
    const said = text.value.trim()
    fill(await parseQuery({ text: said || undefined, audio_url: audioUrl.value }))
    rawText.value = said
  } catch (e) {
    parseError.value = e instanceof Error ? e.message : 'معرفناش نفهم طلبك. املا الفورم بإيدك.'
  } finally {
    parsing.value = false
  }
}

watch(rec.seconds, (s) => s >= MAX_VOICE_SECONDS && rec.stop())
watch(rec.blob, (blob) => blob && understand(blob))

async function submit() {
  if (!canSubmit.value) return
  busy.value = true
  error.value = ''
  const payload: RequestForm = {
    purpose: form.purpose,
    districts: districtList.value,
    budget_min: form.budget_min ? Number(form.budget_min) : null,
    budget_max: Number(form.budget_max),
    bedrooms_min: form.bedrooms_min ? Number(form.bedrooms_min) : null,
    move_in_by: form.move_in_by || null,
    raw_text: rawText.value || undefined,
    summary: summary.value || undefined,
    audio_url: audioUrl.value,
  }
  try {
    const req = await createRequest(payload)
    fee.value = req.fee_egp
    try {
      openCheckout(await waitForCheckout(req), router)
    } catch {
      // The request exists; its page lets the seeker try paying again.
      router.push({ name: 'Request', params: { name: req.name } })
    }
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'حصلت مشكلة. جرّب تاني.'
  } finally {
    busy.value = false
  }
}
</script>
