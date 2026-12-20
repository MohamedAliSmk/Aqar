<template>
  <div class="min-h-screen">
    <AppHeader title="راجع إعلانك" back="/sell" />
    <main class="page flex flex-col gap-5 pt-4">
      <Steps :current="2" />

      <!-- Waiting for the AI -->
      <section v-if="!form && !failed" class="card flex flex-col items-center gap-5 px-6 py-12 text-center">
        <span class="relative flex h-20 w-20 items-center justify-center rounded-full bg-brand-50 text-brand-700">
          <span class="absolute inset-0 animate-ping rounded-full bg-brand-100 opacity-60" />
          <Sparkles class="relative h-9 w-9" />
        </span>
        <div class="flex flex-col gap-1">
          <p class="font-display text-h3">{{ PARSE_STEPS[status] }}</p>
          <p class="text-small text-sand-500">ثواني ونكون جاهزين.</p>
        </div>
        <ol class="flex w-full max-w-xs flex-col gap-2 text-start text-small">
          <li v-for="(s, i) in waitSteps" :key="s.key" class="flex items-center gap-2" :class="i <= waitIndex ? 'text-sand-900' : 'text-sand-400'">
            <CircleCheck v-if="i < waitIndex" class="h-5 w-5 text-brand-600" />
            <Spinner v-else-if="i === waitIndex" class="h-5 w-5 text-brand-600" />
            <Circle v-else class="h-5 w-5" />
            {{ s.label }}
          </li>
        </ol>
      </section>

      <section v-if="failed && !form" class="card card-pad flex flex-col gap-3">
        <FormError :message="failed" />
        <UiButton variant="soft" @click="startManual">املا البيانات بإيدك</UiButton>
      </section>

      <form v-if="form" class="flex flex-col gap-4" @submit.prevent="submit">
        <p v-if="transcript" class="notice notice-neutral">
          <Quote class="mt-0.5 h-4 w-4 shrink-0" />
          <span>سمعناك بتقول: «{{ transcript }}»</span>
        </p>

        <!-- Up to two follow-up questions (PRD FR-1) -->
        <section v-if="questions.length" class="card card-pad flex flex-col gap-4 ring-2 ring-amber-200">
          <p class="flex items-center gap-2 font-display font-semibold text-sand-900">
            <MessageCircleQuestion class="h-5 w-5 text-amber-600" />سؤال سريع
          </p>
          <div v-for="q in questions" :key="q.field" class="flex flex-col gap-2">
            <p class="text-sand-800">{{ q.question }}</p>
            <DraftField v-model="(form as any)[q.field]" :field="q.field" :missing="isMissing(q.field)" id-prefix="q" />
          </div>
        </section>

        <section class="card card-pad flex flex-col gap-4">
          <h2 class="section-title flex items-center gap-2"><Building2 class="h-5 w-5 text-brand-600" />الشقة</h2>
          <div class="grid grid-cols-2 gap-3">
            <DraftField v-for="f in unitFields" :key="f" v-model="(form as any)[f]" :field="f" :missing="isMissing(f)" :unsure="isUnsure(f)" />
          </div>
          <label class="flex cursor-pointer items-center justify-between rounded-xl bg-sand-50 px-4 py-3 font-medium text-sand-800">
            مفروشة
            <input v-model="form.furnished" type="checkbox" class="h-5 w-5 rounded-md border-sand-300 text-brand-700 focus:ring-brand-500" />
          </label>
          <div class="flex flex-col gap-2">
            <span class="field-label">المميزات</span>
            <div class="flex flex-wrap gap-2">
              <button
                v-for="a in AMENITIES"
                :key="a.value"
                type="button"
                class="toggle-pill h-9"
                :aria-pressed="form.amenities.includes(a.value)"
                @click="toggleAmenity(a.value)"
              >
                {{ a.label }}
              </button>
            </div>
          </div>
        </section>

        <section class="card card-pad flex flex-col gap-4">
          <h2 class="section-title flex items-center gap-2"><MapPinIcon class="h-5 w-5 text-brand-600" />المكان</h2>
          <div class="grid grid-cols-2 gap-3">
            <DraftField v-for="f in placeFields" :key="f" v-model="(form as any)[f]" :field="f" :missing="isMissing(f)" :unsure="isUnsure(f)" />
          </div>
          <MapPin v-model="pin" :invalid="showErrors && !pin" />
        </section>

        <section class="card card-pad flex flex-col gap-4">
          <h2 class="section-title flex items-center gap-2"><Wallet class="h-5 w-5 text-brand-600" />السعر</h2>
          <div class="grid grid-cols-2 gap-3">
            <DraftField v-for="f in offerFields" :key="f" v-model="(form as any)[f]" :field="f" :missing="isMissing(f)" :unsure="isUnsure(f)" />
          </div>
        </section>

        <section class="card card-pad flex flex-col gap-3">
          <h2 class="section-title flex items-center gap-2"><Images class="h-5 w-5 text-brand-600" />الصور</h2>
          <p class="-mt-1 text-small text-sand-500">دوس على صورة تخليها الغلاف.</p>
          <div class="grid grid-cols-3 gap-2">
            <button
              v-for="(url, i) in photos"
              :key="url"
              type="button"
              class="relative aspect-square overflow-hidden rounded-xl ring-offset-2 transition"
              :class="i === cover ? 'ring-[3px] ring-brand-600' : 'opacity-90 hover:opacity-100'"
              :aria-pressed="i === cover"
              @click="cover = i"
            >
              <img :src="mediaUrl(url)" class="h-full w-full object-cover" alt="" />
              <span v-if="i === cover" class="chip absolute bottom-1.5 start-1.5 bg-brand-700 text-white"><Star class="h-3 w-3" fill="currentColor" />الغلاف</span>
            </button>
          </div>
          <p v-if="photos.length < 3" class="notice notice-error">
            الصور مش موجودة. <RouterLink to="/sell" class="font-semibold underline">ارجع ارفعها</RouterLink>
          </p>
        </section>

        <section class="card card-pad flex flex-col gap-4">
          <h2 class="section-title flex items-center gap-2"><PenLine class="h-5 w-5 text-brand-600" />العنوان والوصف</h2>
          <div class="field">
            <label for="title" class="field-label">العنوان</label>
            <input id="title" v-model="form.title" class="input" type="text" />
          </div>
          <div class="field">
            <label for="description" class="field-label">الوصف</label>
            <textarea id="description" v-model="form.description" class="input" rows="5" />
          </div>
        </section>

        <!-- PRD flow step 6: the unit may already be listed -->
        <section v-if="dup" ref="dupPanel" class="card card-pad flex flex-col gap-4 ring-2 ring-amber-300">
          <p class="flex items-center gap-2 font-display text-h3 text-sand-900">
            <CopyCheck class="h-6 w-6 text-amber-600" />
            {{ dup.decision === 'attach_to_unit' ? 'الوحدة دي منشورة قبل كده' : 'ممكن تكون الوحدة دي منشورة قبل كده' }}
          </p>
          <div v-if="dup.unit" class="flex gap-3 rounded-xl bg-sand-50 p-2.5">
            <CoverImage :src="dup.unit.cover" class="h-20 w-20 shrink-0 rounded-lg" />
            <div class="flex flex-col justify-center gap-1 text-small text-sand-700">
              <p class="font-medium text-sand-900">{{ unitLine(dup.unit) }}</p>
              <p v-if="dup.unit.listings">عليها {{ dup.unit.listings }} {{ dup.unit.listings === 1 ? 'إعلان' : 'إعلانات' }}</p>
            </div>
          </div>
          <p class="text-small text-sand-700">
            <template v-if="dup.decision === 'attach_to_unit'">إعلانك هيظهر على نفس الوحدة جنب الإعلانات التانية.</template>
            <template v-else>فريقنا هيراجع الإعلان ويتأكد قبل ما يظهر للناس.</template>
            قولنا إنت مين:
          </p>
          <div class="grid grid-cols-2 gap-2">
            <UiButton :loading="publishing && role === 'owner'" :disabled="publishing" @click="publishAs('owner')">أنا المالك</UiButton>
            <UiButton variant="soft" :loading="publishing && role === 'broker'" :disabled="publishing" @click="publishAs('broker')">أنا وسيط عليها</UiButton>
          </div>
          <button type="button" class="link text-small" :disabled="publishing" @click="dup = null">دي شقة تانية؟ ارجع عدّل البيانات</button>
        </section>

        <p v-if="blocked" class="notice notice-error">
          <CircleAlert class="mt-0.5 h-4 w-4 shrink-0" />
          <span>
            إنت نشرت الشقة دي قبل كده.
            <RouterLink :to="{ name: 'MyListings' }" class="font-semibold underline">روح لإعلاناتك</RouterLink>
            وعدّل الإعلان القديم بدل ما تنزلها تاني.
          </span>
        </p>

        <FormError :message="error" />
        <p v-if="checking" class="flex items-center justify-center gap-2 text-small text-sand-600">
          <Spinner class="h-4 w-4" />بنتأكد إن الشقة مش منشورة قبل كده...
        </p>
        <UiButton v-if="!dup" type="submit" size="lg" block :loading="publishing">
          <template #icon><Send class="h-5 w-5" /></template>
          انشر الإعلان
        </UiButton>
      </form>
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  Building2,
  Circle,
  CircleAlert,
  CircleCheck,
  CopyCheck,
  Images,
  MapPin as MapPinIcon,
  MessageCircleQuestion,
  PenLine,
  Quote,
  Send,
  Sparkles,
  Star,
  Wallet,
} from 'lucide-vue-next'
import Steps from '@/components/ListingSteps.vue'
import AppHeader from '@/components/ui/AppHeader.vue'
import CoverImage from '@/components/ui/CoverImage.vue'
import FormError from '@/components/ui/FormError.vue'
import Spinner from '@/components/ui/Spinner.vue'
import UiButton from '@/components/ui/UiButton.vue'
import DraftField from '@/components/DraftField.vue'
import MapPin, { type LatLng } from '@/components/MapPin.vue'
import { ApiError } from '@/lib/api'
import { mediaUrl } from '@/lib/native'
import {
  AMENITIES,
  checkDuplicates,
  clearPhotos,
  dedupStatus,
  loadPhotos,
  PARSE_STEPS,
  parseStatus,
  publish,
  type DedupState,
  type Draft,
  type ParseStatus,
  type PublishData,
  type Question,
  type UnitSummary,
} from '@/lib/listing'

const props = defineProps<{ listing: string }>()
const router = useRouter()

// Must match REQUIRED in apps/aqar/aqar/listings/fields.py.
const REQUIRED = [
  'purpose', 'property_type', 'governorate', 'city', 'district', 'area_sqm',
  'bedrooms', 'bathrooms', 'price_egp', 'payment', 'advertiser_role',
]
const unitFields = ['property_type', 'area_sqm', 'bedrooms', 'bathrooms', 'floor', 'finishing']
const placeFields = ['governorate', 'city', 'district', 'compound']
const offerFields = ['purpose', 'price_egp', 'payment', 'deposit_egp', 'advertiser_role']
const POLL_MS = 1500

type Form = Omit<Draft, 'confidence' | 'missing_fields' | 'low_confidence'>

const status = ref<ParseStatus>('queued')
const failed = ref('')
const transcript = ref('')
const form = ref<Form | null>(null)
const lowConfidence = ref<string[]>([])
const questions = ref<Question[]>([])
const pin = ref<LatLng | null>(null)
const photos = ref<string[]>(loadPhotos(props.listing))
const cover = ref(0)
const showErrors = ref(false)
const publishing = ref(false)
const error = ref('')
const checking = ref(false)
const dup = ref<DedupState | null>(null)
const dupPanel = ref<HTMLElement | null>(null)
const blocked = ref(false)
const role = ref<string | null>(null)
let timer: number | undefined

const waitSteps = [
  { key: 'queued', label: 'استلمنا كلامك' },
  { key: 'transcribing', label: 'بنسمع الفويس' },
  { key: 'extracting', label: 'بنطلّع بيانات الشقة' },
]
const waitIndex = computed(() => Math.max(0, waitSteps.findIndex((s) => s.key === status.value)))
let purpose: Draft['purpose'] = null

function emptyForm(): Form {
  return {
    purpose, property_type: 'apartment', governorate: null, city: null, district: null, compound: null,
    area_sqm: null, bedrooms: null, bathrooms: null, floor: null, finishing: null, furnished: false,
    price_egp: null, payment: purpose === 'rent' ? 'monthly' : null, deposit_egp: null, amenities: [],
    advertiser_role: null, title: '', description: '',
  }
}

async function poll() {
  try {
    const s = await parseStatus(props.listing)
    status.value = s.status
    purpose = s.purpose
    transcript.value = s.transcript
    if (s.status === 'done' && s.draft) {
      const { confidence: _c, missing_fields: _m, low_confidence, ...rest } = s.draft
      form.value = { ...rest, furnished: !!rest.furnished }
      lowConfidence.value = low_confidence ?? []
      questions.value = s.questions ?? []
      return
    }
    if (s.status === 'failed') {
      failed.value = s.error || 'حصلت مشكلة.'
      return
    }
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) {
      failed.value = 'الإعلان مش موجود.'
      return
    }
  }
  timer = window.setTimeout(poll, POLL_MS)
}

function startManual() {
  form.value = emptyForm()
}

function isMissing(f: string) {
  const v = (form.value as any)?.[f]
  return REQUIRED.includes(f) && (v === null || v === '' || v === undefined)
}

function isUnsure(f: string) {
  return lowConfidence.value.includes(f)
}

function toggleAmenity(a: string) {
  const list = form.value!.amenities
  const i = list.indexOf(a)
  if (i >= 0) list.splice(i, 1)
  else list.push(a)
}

function payload(): PublishData {
  return {
    ...form.value!,
    lat: pin.value!.lat,
    lng: pin.value!.lng,
    images: photos.value,
    cover_index: cover.value,
  }
}

function unitLine(u: UnitSummary) {
  return [
    u.district,
    u.compound,
    u.bedrooms != null ? `${u.bedrooms} أوض` : null,
    u.area_sqm ? `${u.area_sqm} متر` : null,
    u.floor != null ? `الدور ${u.floor}` : null,
  ]
    .filter(Boolean)
    .join(' · ')
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))
const DEDUP_TIMEOUT_MS = 90_000

/** Run the duplicate check and wait for its result (PRD flow step 6). */
async function runCheck(): Promise<DedupState> {
  await checkDuplicates(props.listing, payload())
  const started = Date.now()
  while (Date.now() - started < DEDUP_TIMEOUT_MS) {
    await sleep(POLL_MS)
    const s = await dedupStatus(props.listing)
    if (s.status === 'done' || s.status === 'failed') return s
  }
  throw new ApiError('الفحص أخد وقت أطول من العادي. جرّب تاني.', null, 0)
}

async function finish() {
  const out = await publish(props.listing, payload())
  clearPhotos(props.listing)
  router.push({
    name: 'MyListings',
    query: out.status === 'review' ? { review: props.listing } : { published: props.listing },
  })
}

async function submit() {
  showErrors.value = true
  error.value = ''
  blocked.value = false
  if (REQUIRED.some(isMissing)) {
    error.value = 'كمّل الخانات اللي عليها "ناقص".'
    return
  }
  if (!pin.value) {
    error.value = 'حدد مكان الشقة على الخريطة.'
    return
  }
  publishing.value = true
  checking.value = true
  try {
    const result = await runCheck()
    checking.value = false
    if (result.status === 'failed') {
      error.value = result.error || 'حصلت مشكلة. جرّب تاني.'
    } else if (result.decision === 'block_same_advertiser') {
      blocked.value = true
    } else if (result.decision === 'new_unit') {
      await finish()
    } else {
      dup.value = result
      await nextTick()
      dupPanel.value?.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'حصلت مشكلة. جرّب تاني.'
  } finally {
    checking.value = false
    publishing.value = false
  }
}

/** "أنا المالك" / "أنا وسيط عليها" on a unit that is already listed. */
async function publishAs(r: 'owner' | 'broker') {
  role.value = r
  form.value!.advertiser_role = r
  error.value = ''
  publishing.value = true
  try {
    await finish()
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'حصلت مشكلة. جرّب تاني.'
    if (e instanceof ApiError && e.excType === 'DedupCheckRequired') dup.value = null
  } finally {
    publishing.value = false
  }
}

onMounted(poll)
onBeforeUnmount(() => window.clearTimeout(timer))
</script>
