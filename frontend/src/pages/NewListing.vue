<template>
  <div class="min-h-screen">
    <AppHeader title="اعرض شقتك" />
    <main class="page flex flex-col gap-5 pt-4">
      <Steps :current="1" />

      <section class="flex flex-col gap-2">
        <p class="field-label">عايز</p>
        <div class="segmented w-full">
          <button v-for="p in purposes" :key="p.value" type="button" class="h-11 text-body" :aria-pressed="purpose === p.value" @click="purpose = p.value">
            <component :is="p.icon" class="h-4 w-4" />{{ p.label }}
          </button>
        </div>
      </section>

      <!-- Voice first (PRD FR-1) -->
      <section class="card flex flex-col items-center gap-4 overflow-hidden p-6 text-center">
        <div class="flex flex-col gap-1">
          <h2 class="section-title">احكي عن الشقة بصوتك</h2>
          <p class="text-small text-sand-500">
            قول مثلًا: «شقة 3 أوض في التجمع، 160 متر، الدور التاني، سوبر لوكس، 15 ألف في الشهر». لحد دقيقتين.
          </p>
        </div>
        <template v-if="rec.supported">
          <template v-if="rec.blob.value && !rec.recording.value">
            <audio :src="audioUrl" controls class="w-full" />
            <UiButton variant="ghost" size="sm" @click="rec.discard()">
              <template #icon><RotateCcw class="h-4 w-4" /></template>
              امسح وسجّل تاني
            </UiButton>
          </template>
          <template v-else>
            <MicButton size="lg" tone="solid" :recording="rec.recording.value" label="ابدأ التسجيل" @click="rec.recording.value ? rec.stop() : rec.start()" />
            <p v-if="rec.recording.value" class="flex items-center gap-2 font-semibold tabular-nums text-accent-600" dir="ltr">
              <span class="h-2 w-2 animate-pulse rounded-full bg-accent-500" />
              {{ formatSeconds(rec.seconds.value) }} / {{ formatSeconds(MAX_SECONDS) }}
            </p>
            <p v-else class="text-small font-medium text-brand-700">دوس وابدأ اتكلم</p>
          </template>
        </template>
        <p v-else class="notice notice-neutral">المتصفح ده مش بيسجّل صوت. اكتب الإعلان تحت.</p>
        <FormError :message="rec.error.value" />
      </section>

      <div class="field">
        <label for="text" class="field-label">أو اكتب (أو زوّد على الفويس)</label>
        <textarea id="text" v-model="text" class="input" rows="4" placeholder="اكتب أي حاجة عن الشقة بالطريقة اللي تريحك" />
      </div>

      <section class="flex flex-col gap-3">
        <div class="flex items-baseline justify-between">
          <h2 class="section-title">الصور</h2>
          <span class="text-small" :class="photosOk ? 'text-brand-700' : 'text-sand-500'">
            {{ formatNumber(uploaded.length) }} من {{ formatNumber(MIN_PHOTOS) }} على الأقل (لحد {{ formatNumber(MAX_PHOTOS) }})
          </span>
        </div>
        <div class="h-1.5 overflow-hidden rounded-full bg-sand-100">
          <div class="h-full rounded-full bg-brand-600 transition-all" :style="{ width: `${Math.min(100, (uploaded.length / MIN_PHOTOS) * 100)}%` }" />
        </div>
        <div class="grid grid-cols-3 gap-2">
          <div v-for="(p, i) in photos" :key="p.id" class="relative aspect-square overflow-hidden rounded-xl bg-sand-100">
            <img :src="p.preview" class="h-full w-full object-cover" :class="p.url ? '' : 'opacity-50'" alt="" />
            <span v-if="!p.url && !p.failed" class="absolute inset-0 flex items-center justify-center"><Spinner class="h-6 w-6 text-brand-700" /></span>
            <span v-if="p.failed" class="absolute inset-0 flex items-center justify-center bg-red-50/90 text-cap font-semibold text-red-700">فشل</span>
            <span v-if="i === 0 && p.url" class="chip absolute bottom-1.5 start-1.5 bg-white/95 text-sand-800">الغلاف</span>
            <button type="button" class="absolute end-1.5 top-1.5 flex h-7 w-7 items-center justify-center rounded-full bg-sand-900/60 text-white backdrop-blur" aria-label="امسح" @click="removePhoto(i)">
              <X class="h-4 w-4" />
            </button>
          </div>
          <template v-if="native && photos.length < MAX_PHOTOS">
            <button type="button" class="photo-add" @click="addNative('camera')"><Camera class="h-7 w-7" />صوّر</button>
            <button type="button" class="photo-add" @click="addNative('gallery')"><ImagePlus class="h-7 w-7" />من المعرض</button>
          </template>
          <label v-else-if="photos.length < MAX_PHOTOS" class="photo-add cursor-pointer">
            <ImagePlus class="h-7 w-7" />
            ضيف صور
            <input type="file" accept="image/*" multiple class="hidden" @change="addPhotos" />
          </label>
        </div>
      </section>

      <FormError :message="error" />
    </main>

    <!-- Sticky next step -->
    <footer class="fixed inset-x-0 bottom-0 z-30 border-t border-sand-100 bg-white/95 backdrop-blur-md" style="padding-bottom: max(0.75rem, env(safe-area-inset-bottom))">
      <div class="mx-auto flex max-w-lg flex-col gap-1.5 px-4 pt-3">
        <UiButton size="lg" block :loading="submitting" :disabled="!canSubmit" @click="submit">
          كمّل للمراجعة
          <ArrowLeft class="h-5 w-5" />
        </UiButton>
        <p v-if="!photosOk" class="text-center text-cap text-sand-500">محتاجين {{ formatNumber(MIN_PHOTOS) }} صور على الأقل.</p>
        <p v-else-if="!rec.blob.value && !text.trim()" class="text-center text-cap text-sand-500">سجّل فويس أو اكتب عن الشقة.</p>
      </div>
    </footer>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowLeft, Camera, ImagePlus, KeyRound, RotateCcw, Tag, X } from 'lucide-vue-next'
import Steps from '@/components/ListingSteps.vue'
import AppHeader from '@/components/ui/AppHeader.vue'
import FormError from '@/components/ui/FormError.vue'
import MicButton from '@/components/ui/MicButton.vue'
import Spinner from '@/components/ui/Spinner.vue'
import UiButton from '@/components/ui/UiButton.vue'
import { formatNumber } from '@/lib/search'
import { ApiError } from '@/lib/api'
import { compressImage, savePhotos, startParse, uploadMedia, type Purpose } from '@/lib/listing'
import { formatSeconds, MAX_SECONDS, useRecorder } from '@/lib/recorder'
import { isNativeApp, pickPhotos } from '@/lib/native'

const MIN_PHOTOS = 3
const MAX_PHOTOS = 20

interface Photo {
  id: number
  preview: string
  url: string | null
  failed: boolean
}

const router = useRouter()
const native = isNativeApp()
const rec = useRecorder()
const purposes = [
  { value: 'rent', label: 'أأجّر', icon: KeyRound },
  { value: 'sale', label: 'أبيع', icon: Tag },
] satisfies { value: Purpose; label: string; icon: unknown }[]
const purpose = ref<Purpose>('rent')
const text = ref('')
const photos = ref<Photo[]>([])
const submitting = ref(false)
const error = ref('')
let nextId = 1

const audioUrl = ref('')
watch(rec.blob, (b) => {
  if (audioUrl.value) URL.revokeObjectURL(audioUrl.value)
  audioUrl.value = b ? URL.createObjectURL(b) : ''
})

const uploaded = computed(() => photos.value.filter((p) => p.url))
const photosOk = computed(() => uploaded.value.length >= MIN_PHOTOS)
const canSubmit = computed(
  () =>
    !rec.recording.value &&
    (!!rec.blob.value || text.value.trim().length > 0) &&
    photosOk.value &&
    photos.value.every((p) => p.url || p.failed),
)

async function addPhotos(e: Event) {
  const input = e.target as HTMLInputElement
  const files = Array.from(input.files ?? [])
  input.value = ''
  await addFiles(files)
}

/** Store apps: the native camera or gallery instead of the browser file picker. */
async function addNative(source: 'camera' | 'gallery') {
  error.value = ''
  try {
    await addFiles(await pickPhotos(source, MAX_PHOTOS - photos.value.length))
  } catch {
    error.value =
      source === 'camera'
        ? 'معرفناش نفتح الكاميرا. اسمح للتطبيق بالكاميرا من الإعدادات.'
        : 'معرفناش نفتح الصور. اسمح للتطبيق بالصور من الإعدادات.'
  }
}

async function addFiles(all: File[]) {
  const files = all.slice(0, MAX_PHOTOS - photos.value.length)
  for (const file of files) {
    const photo: Photo = { id: nextId++, preview: URL.createObjectURL(file), url: null, failed: false }
    photos.value.push(photo)
    const entry = photos.value[photos.value.length - 1]
    try {
      const blob = await compressImage(file)
      entry.url = await uploadMedia(blob, 'image', `photo-${photo.id}.jpg`)
    } catch {
      entry.failed = true
    }
  }
}

function removePhoto(i: number) {
  URL.revokeObjectURL(photos.value[i].preview)
  photos.value.splice(i, 1)
}

async function submit() {
  error.value = ''
  submitting.value = true
  try {
    let audio_url: string | undefined
    if (rec.blob.value) {
      const ext = rec.blob.value.type.includes('mp4') ? 'm4a' : rec.blob.value.type.includes('ogg') ? 'ogg' : 'webm'
      audio_url = await uploadMedia(rec.blob.value, 'audio', `voice.${ext}`)
    }
    const res = await startParse({ purpose: purpose.value, text: text.value.trim() || undefined, audio_url })
    savePhotos(res.listing, uploaded.value.map((p) => p.url!))
    router.push({ name: 'ReviewListing', params: { listing: res.listing } })
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'حصلت مشكلة. جرّب تاني.'
  } finally {
    submitting.value = false
  }
}

onBeforeUnmount(() => {
  photos.value.forEach((p) => URL.revokeObjectURL(p.preview))
  if (audioUrl.value) URL.revokeObjectURL(audioUrl.value)
})
</script>
