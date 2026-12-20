<template>
  <main class="mx-auto flex min-h-screen max-w-md flex-col gap-6 p-6">
    <header class="flex flex-col gap-2">
      <RouterLink to="/" class="text-sm text-ink-gray-5">→ الرئيسية</RouterLink>
      <h1 class="text-2xl font-bold text-ink-gray-9">اعرض شقتك</h1>
      <p class="text-base text-ink-gray-6">احكي عن الشقة بصوتك أو اكتب، وإحنا نملا البيانات. إنت بس تراجع.</p>
    </header>

    <section class="flex flex-col gap-2">
      <p class="text-sm text-ink-gray-6">عايز</p>
      <div class="grid grid-cols-2 gap-2">
        <button
          v-for="p in purposes"
          :key="p.value"
          type="button"
          class="rounded-lg border p-3 text-center font-medium"
          :class="purpose === p.value ? 'border-outline-gray-5 bg-surface-gray-3 text-ink-gray-9' : 'border-outline-gray-2 text-ink-gray-7'"
          @click="purpose = p.value"
        >
          {{ p.label }}
        </button>
      </div>
    </section>

    <section class="flex flex-col gap-3 rounded-lg border border-outline-gray-2 p-4">
      <p class="font-medium text-ink-gray-8">سجّل فويس</p>
      <p class="text-sm text-ink-gray-5">
        قول مثلًا: "شقة 3 أوض في التجمع، 160 متر، الدور التاني، سوبر لوكس، 15 ألف في الشهر". لحد دقيقتين.
      </p>
      <template v-if="rec.supported">
        <div v-if="rec.recording.value" class="flex items-center gap-3">
          <span class="h-3 w-3 animate-pulse rounded-full bg-surface-red-5" />
          <span class="font-medium tabular-nums" dir="ltr">{{ formatSeconds(rec.seconds.value) }} / {{ formatSeconds(MAX_SECONDS) }}</span>
          <Button class="ms-auto" variant="solid" theme="red" @click="rec.stop()">وقّف</Button>
        </div>
        <div v-else-if="rec.blob.value" class="flex flex-col gap-2">
          <audio :src="audioUrl" controls class="w-full" />
          <Button variant="subtle" @click="rec.discard()">امسح وسجّل تاني</Button>
        </div>
        <Button v-else variant="subtle" size="lg" @click="rec.start()">ابدأ التسجيل</Button>
      </template>
      <p v-else class="text-sm text-ink-gray-5">المتصفح ده مش بيسجّل صوت. اكتب الإعلان تحت.</p>
      <ErrorMessage :message="rec.error.value" />
    </section>

    <FormControl
      v-model="text"
      type="textarea"
      label="أو اكتب (أو زوّد على الفويس)"
      placeholder="اكتب أي حاجة عن الشقة بالطريقة اللي تريحك"
      :rows="4"
    />

    <section class="flex flex-col gap-3">
      <div class="flex items-baseline justify-between">
        <p class="font-medium text-ink-gray-8">الصور</p>
        <span class="text-sm text-ink-gray-5">{{ photos.length }} (من {{ MIN_PHOTOS }} لـ {{ MAX_PHOTOS }} صورة)</span>
      </div>
      <div class="grid grid-cols-3 gap-2">
        <div v-for="(p, i) in photos" :key="p.id" class="relative aspect-square overflow-hidden rounded-lg bg-surface-gray-2">
          <img :src="p.preview" class="h-full w-full object-cover" :class="p.url ? '' : 'opacity-50'" alt="" />
          <span v-if="!p.url && !p.failed" class="absolute inset-0 flex items-center justify-center text-xs text-ink-gray-8">بيترفع...</span>
          <span v-if="p.failed" class="absolute inset-0 flex items-center justify-center bg-surface-red-2 text-xs text-ink-red-4">فشل</span>
          <button type="button" class="absolute end-1 top-1 rounded-full bg-surface-white px-2 text-sm" aria-label="امسح" @click="removePhoto(i)">×</button>
        </div>
        <template v-if="native && photos.length < MAX_PHOTOS">
          <button
            type="button"
            class="flex aspect-square flex-col items-center justify-center gap-1 rounded-lg border border-dashed border-outline-gray-3 text-sm text-ink-gray-7"
            @click="addNative('camera')"
          >
            <span class="text-2xl">📷</span>صوّر
          </button>
          <button
            type="button"
            class="flex aspect-square flex-col items-center justify-center gap-1 rounded-lg border border-dashed border-outline-gray-3 text-sm text-ink-gray-7"
            @click="addNative('gallery')"
          >
            <span class="text-2xl">🖼️</span>من المعرض
          </button>
        </template>
        <label
          v-else-if="photos.length < MAX_PHOTOS"
          class="flex aspect-square cursor-pointer items-center justify-center rounded-lg border border-dashed border-outline-gray-3 text-3xl text-ink-gray-5"
        >
          +
          <input type="file" accept="image/*" multiple class="hidden" @change="addPhotos" />
        </label>
      </div>
    </section>

    <ErrorMessage :message="error" />
    <Button variant="solid" size="lg" :loading="submitting" :disabled="!canSubmit" @click="submit">
      كمّل للمراجعة
    </Button>
    <p v-if="!photosOk" class="-mt-4 text-center text-sm text-ink-gray-5">محتاجين {{ MIN_PHOTOS }} صور على الأقل.</p>
  </main>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Button, ErrorMessage, FormControl } from 'frappe-ui'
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
const purposes: { value: Purpose; label: string }[] = [
  { value: 'rent', label: 'أأجّر' },
  { value: 'sale', label: 'أبيع' },
]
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
