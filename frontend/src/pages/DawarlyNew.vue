<template>
  <main class="mx-auto flex min-h-screen max-w-md flex-col gap-5 p-6">
    <header class="flex flex-col gap-2">
      <RouterLink to="/" class="text-sm text-ink-gray-5">→ الرئيسية</RouterLink>
      <h1 class="text-2xl font-bold text-ink-gray-9">دوّرلي</h1>
      <p class="text-ink-gray-6">قولنا بتدور على إيه، وفريقنا يدوّرلك ويبعتلك ترشيحات هنا وعلى واتساب.</p>
    </header>

    <section class="flex flex-col gap-2 rounded-lg border border-outline-gray-2 p-3">
      <p class="text-sm font-medium text-ink-gray-8">قول أو اكتب طلبك</p>
      <div class="flex items-center gap-2">
        <input
          v-model="text"
          class="min-w-0 flex-1 rounded border-outline-gray-2 text-base"
          placeholder="عايز شقة 3 أوض في التجمع تحت 15 ألف، أنقل أول الشهر"
          :disabled="parsing || rec.recording.value"
          @keydown.enter.prevent="understand()"
        />
        <button
          v-if="rec.supported"
          type="button"
          class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full"
          :class="rec.recording.value ? 'animate-pulse bg-surface-red-5 text-ink-white' : 'bg-surface-gray-2 text-ink-gray-8'"
          :aria-label="rec.recording.value ? 'وقّف التسجيل' : 'سجّل طلبك'"
          :disabled="parsing"
          @click="rec.recording.value ? rec.stop() : rec.start()"
        >
          <svg v-if="!rec.recording.value" viewBox="0 0 24 24" class="h-5 w-5" fill="currentColor" aria-hidden="true">
            <path d="M12 14a3 3 0 0 0 3-3V5a3 3 0 1 0-6 0v6a3 3 0 0 0 3 3Zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.92V21h2v-3.08A7 7 0 0 0 19 11h-2Z" />
          </svg>
          <span v-else class="h-3 w-3 rounded-sm bg-surface-white" />
        </button>
        <Button :loading="parsing" :disabled="!text.trim() || rec.recording.value" @click="understand()">املا</Button>
      </div>
      <p v-if="rec.recording.value" class="text-sm text-ink-gray-6">بنسمعك... ({{ formatSeconds(rec.seconds.value) }})</p>
      <p v-else-if="parsing" class="text-sm text-ink-gray-6">بنفهم طلبك...</p>
      <p v-else-if="filled" class="text-sm text-ink-green-7">ملينا الفورم من كلامك. راجعه تحت.</p>
      <ErrorMessage :message="parseError || rec.error.value" />
    </section>

    <form class="flex flex-col gap-4" @submit.prevent="submit">
      <div class="grid grid-cols-2 gap-2">
        <Button
          v-for="p in purposes"
          :key="p.value"
          type="button"
          :variant="form.purpose === p.value ? 'solid' : 'subtle'"
          @click="form.purpose = p.value"
        >
          {{ p.label }}
        </Button>
      </div>
      <FormControl v-model="districts" label="المنطقة (افصل بفاصلة لو أكتر من واحدة)" placeholder="التجمع الخامس، الرحاب" />
      <div class="grid grid-cols-2 gap-2">
        <FormControl v-model="form.budget_min" type="number" inputmode="numeric" label="أقل ميزانية" placeholder="اختياري" />
        <FormControl
          v-model="form.budget_max"
          type="number"
          inputmode="numeric"
          :label="form.purpose === 'rent' ? 'أقصى إيجار في الشهر' : 'أقصى سعر'"
        />
      </div>
      <div class="grid grid-cols-2 gap-2">
        <FormControl v-model="form.bedrooms_min" type="select" :options="roomOptions" label="عدد الأوض" />
        <FormControl v-model="form.move_in_by" type="date" label="عايز تنقل قبل" placeholder="اختياري" :min="todayIso" />
      </div>

      <section class="flex flex-col gap-1 rounded-lg bg-surface-gray-1 p-3 text-sm text-ink-gray-7">
        <p class="font-medium text-ink-gray-9">رسوم جدية {{ formatMoney(fee) }} ج.م</p>
        <p>بتتخصم من العمولة لو قفلنا الصفقة.</p>
        <p>لو مبعتناش ترشيحات خلال {{ slaHours }} ساعة، فلوسك بترجعلك أوتوماتيك.</p>
      </section>

      <ErrorMessage :message="error" />
      <Button type="submit" variant="solid" size="lg" :loading="busy" :disabled="!canSubmit">
        ادفع {{ formatMoney(fee) }} ج.م وابدأ
      </Button>
    </form>
  </main>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button, ErrorMessage, FormControl } from 'frappe-ui'
import { createRequest, formatMoney, requestInfo, openCheckout, waitForCheckout, type RequestForm } from '@/lib/dawarly'
import { uploadMedia, type Purpose } from '@/lib/listing'
import { formatSeconds, useRecorder } from '@/lib/recorder'
import { parseQuery, type ParsedFilters } from '@/lib/search'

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
const roomOptions = [{ label: 'أي عدد', value: '' }, ...[1, 2, 3, 4, 5].map((n) => ({ label: `${n}+`, value: String(n) }))]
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
