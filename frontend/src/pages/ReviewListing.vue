<template>
  <main class="mx-auto flex min-h-screen max-w-md flex-col gap-6 p-6">
    <header class="flex flex-col gap-2">
      <RouterLink to="/sell" class="text-sm text-ink-gray-5">→ رجوع</RouterLink>
      <h1 class="text-2xl font-bold text-ink-gray-9">راجع إعلانك</h1>
    </header>

    <!-- Waiting for the AI -->
    <section v-if="!form && !failed" class="flex flex-col items-center gap-3 py-16 text-center">
      <LoadingIndicator class="h-6 w-6 text-ink-gray-6" />
      <p class="text-lg text-ink-gray-8">{{ PARSE_STEPS[status] }}</p>
      <p class="text-sm text-ink-gray-5">ثواني ونكون جاهزين.</p>
    </section>

    <section v-if="failed && !form" class="flex flex-col gap-3 rounded-lg border border-outline-red-2 p-4">
      <p class="text-ink-red-4">{{ failed }}</p>
      <Button variant="subtle" @click="startManual">املا البيانات بإيدي</Button>
    </section>

    <form v-if="form" class="flex flex-col gap-6" @submit.prevent="submit">
      <p v-if="transcript" class="rounded-lg bg-surface-gray-2 p-3 text-sm text-ink-gray-6">
        سمعناك بتقول: "{{ transcript }}"
      </p>

      <!-- Up to two follow-up questions (PRD FR-1) -->
      <section v-if="questions.length" class="flex flex-col gap-4 rounded-lg border border-outline-amber-2 bg-surface-amber-1 p-4">
        <p class="font-medium text-ink-gray-8">سؤال سريع</p>
        <div v-for="q in questions" :key="q.field" class="flex flex-col gap-1">
          <p class="text-ink-gray-8">{{ q.question }}</p>
          <DraftField v-model="(form as any)[q.field]" :field="q.field" :missing="isMissing(q.field)" id-prefix="q" />
        </div>
      </section>

      <section class="flex flex-col gap-4">
        <p class="font-medium text-ink-gray-8">الشقة</p>
        <div class="grid grid-cols-2 gap-3">
          <DraftField
            v-for="f in unitFields"
            :key="f"
            v-model="(form as any)[f]"
            :field="f"
            :missing="isMissing(f)"
            :unsure="isUnsure(f)"
          />
        </div>
        <label class="flex items-center gap-2 text-ink-gray-8">
          <input v-model="form.furnished" type="checkbox" /> مفروشة
        </label>
        <div class="flex flex-wrap gap-2">
          <button
            v-for="a in AMENITIES"
            :key="a.value"
            type="button"
            class="rounded-full border px-3 py-1 text-sm"
            :class="form.amenities.includes(a.value) ? 'border-outline-gray-5 bg-surface-gray-3 text-ink-gray-9' : 'border-outline-gray-2 text-ink-gray-6'"
            @click="toggleAmenity(a.value)"
          >
            {{ a.label }}
          </button>
        </div>
      </section>

      <section class="flex flex-col gap-4">
        <p class="font-medium text-ink-gray-8">المكان</p>
        <div class="grid grid-cols-2 gap-3">
          <DraftField
            v-for="f in placeFields"
            :key="f"
            v-model="(form as any)[f]"
            :field="f"
            :missing="isMissing(f)"
            :unsure="isUnsure(f)"
          />
        </div>
        <MapPin v-model="pin" :invalid="showErrors && !pin" />
      </section>

      <section class="flex flex-col gap-4">
        <p class="font-medium text-ink-gray-8">السعر</p>
        <div class="grid grid-cols-2 gap-3">
          <DraftField
            v-for="f in offerFields"
            :key="f"
            v-model="(form as any)[f]"
            :field="f"
            :missing="isMissing(f)"
            :unsure="isUnsure(f)"
          />
        </div>
      </section>

      <section class="flex flex-col gap-3">
        <p class="font-medium text-ink-gray-8">الصور <span class="text-sm text-ink-gray-5">(دوس على صورة تخليها الغلاف)</span></p>
        <div class="grid grid-cols-3 gap-2">
          <button
            v-for="(url, i) in photos"
            :key="url"
            type="button"
            class="relative aspect-square overflow-hidden rounded-lg border-2"
            :class="i === cover ? 'border-outline-gray-5' : 'border-transparent'"
            @click="cover = i"
          >
            <img :src="url" class="h-full w-full object-cover" alt="" />
            <span v-if="i === cover" class="absolute bottom-1 start-1 rounded bg-surface-white px-1.5 text-xs">الغلاف</span>
          </button>
        </div>
        <p v-if="photos.length < 3" class="text-sm text-ink-red-4">
          الصور مش موجودة. <RouterLink to="/sell" class="underline">ارجع ارفعها</RouterLink>
        </p>
      </section>

      <section class="flex flex-col gap-3">
        <p class="font-medium text-ink-gray-8">العنوان والوصف</p>
        <FormControl v-model="form.title" label="العنوان" type="text" />
        <FormControl v-model="form.description" label="الوصف" type="textarea" :rows="4" />
      </section>

      <ErrorMessage :message="error" />
      <Button variant="solid" size="lg" type="submit" :loading="publishing">انشر الإعلان</Button>
    </form>
  </main>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Button, ErrorMessage, FormControl, LoadingIndicator } from 'frappe-ui'
import DraftField from '@/components/DraftField.vue'
import MapPin, { type LatLng } from '@/components/MapPin.vue'
import { ApiError } from '@/lib/api'
import {
  AMENITIES,
  clearPhotos,
  loadPhotos,
  PARSE_STEPS,
  parseStatus,
  publish,
  type Draft,
  type ParseStatus,
  type Question,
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
let timer: number | undefined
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

async function submit() {
  showErrors.value = true
  error.value = ''
  if (REQUIRED.some(isMissing)) {
    error.value = 'كمّل الخانات اللي عليها "ناقص".'
    return
  }
  if (!pin.value) {
    error.value = 'حدد مكان الشقة على الخريطة.'
    return
  }
  publishing.value = true
  try {
    await publish(props.listing, {
      ...form.value!,
      lat: pin.value.lat,
      lng: pin.value.lng,
      images: photos.value,
      cover_index: cover.value,
    })
    clearPhotos(props.listing)
    router.push({ name: 'MyListings', query: { published: props.listing } })
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'حصلت مشكلة. جرّب تاني.'
  } finally {
    publishing.value = false
  }
}

onMounted(poll)
onBeforeUnmount(() => window.clearTimeout(timer))
</script>
