<template>
  <main class="mx-auto flex min-h-screen max-w-md flex-col gap-5 pb-28">
    <header class="flex items-center justify-between p-4 pb-0">
      <button type="button" class="text-sm text-ink-gray-5" @click="back">→ رجوع</button>
      <button
        v-if="unit"
        type="button"
        class="flex items-center gap-1 text-sm"
        :class="unit.is_favorite ? 'text-ink-red-4' : 'text-ink-gray-7'"
        :disabled="saving"
        @click="favorite"
      >
        <span class="text-lg leading-none">{{ unit.is_favorite ? '♥' : '♡' }}</span>
        {{ unit.is_favorite ? 'في المفضلة' : 'احفظ' }}
      </button>
    </header>

    <p v-if="loading" class="p-4 text-ink-gray-5">بنحمّل...</p>
    <section v-else-if="error" class="flex flex-col gap-3 p-4">
      <p class="text-ink-gray-8">{{ error }}</p>
      <Button variant="subtle" @click="router.push({ name: 'Search' })">دوّر على شقق تانية</Button>
    </section>

    <template v-else-if="unit">
      <!-- Gallery: swipe on phones, scroll on desktop. -->
      <div class="flex snap-x snap-mandatory gap-2 overflow-x-auto px-4" dir="ltr">
        <img
          v-for="(src, i) in unit.images"
          :key="src"
          :src="mediaUrl(src)"
          :alt="`صورة ${i + 1}`"
          class="h-64 w-[85%] shrink-0 snap-center rounded-lg bg-surface-gray-2 object-cover"
          :loading="i > 1 ? 'lazy' : 'eager'"
        />
        <div v-if="!unit.images.length" class="h-64 w-full rounded-lg bg-surface-gray-2" />
      </div>

      <section class="flex flex-col gap-1 px-4">
        <p class="text-2xl font-bold text-ink-gray-9">{{ headlinePrice }}</p>
        <h1 class="text-lg text-ink-gray-9">{{ unit.title }}</h1>
        <p class="text-sm text-ink-gray-6">{{ place(unit) }}</p>
      </section>

      <section class="mx-4 grid grid-cols-3 gap-2 rounded-lg bg-surface-gray-1 p-3 text-center text-sm">
        <div v-for="s in specs" :key="s.label" class="flex flex-col">
          <span class="font-medium text-ink-gray-9">{{ s.value }}</span>
          <span class="text-ink-gray-5">{{ s.label }}</span>
        </div>
      </section>

      <section v-if="unit.amenities.length" class="flex flex-wrap gap-2 px-4">
        <span v-for="a in unit.amenities" :key="a" class="rounded-full bg-surface-gray-2 px-3 py-1 text-sm text-ink-gray-7">
          {{ amenityLabel(a) }}
        </span>
      </section>

      <p v-if="unit.description" class="whitespace-pre-line px-4 text-ink-gray-8">{{ unit.description }}</p>

      <section class="flex flex-col gap-2 px-4">
        <h2 class="font-medium text-ink-gray-9">
          {{ unit.advertisers.length > 1 ? `${formatNumber(unit.advertisers.length)} معلنين على الشقة دي` : 'المعلن' }}
        </h2>
        <article
          v-for="a in unit.advertisers"
          :key="a.listing"
          class="flex flex-col gap-2 rounded-lg border p-3"
          :class="a.listing === selected?.listing ? 'border-outline-gray-5' : 'border-outline-gray-2'"
          @click="selectedListing = a.listing"
        >
          <div class="flex items-center justify-between">
            <span class="font-medium text-ink-gray-9">
              {{ a.display_name }}
              <span class="rounded px-1.5 text-xs" :class="a.role === 'owner' ? 'bg-surface-green-2 text-ink-green-7' : 'bg-surface-gray-2 text-ink-gray-7'">
                {{ a.role === 'owner' ? 'المالك' : 'سمسار' }}
              </span>
              <span v-if="a.is_mine" class="text-xs text-ink-gray-5">(إعلانك)</span>
            </span>
            <span class="font-bold text-ink-gray-9">{{ listingPrice(a) }}</span>
          </div>
          <p class="text-sm text-ink-gray-6">
            {{ a.purpose === 'rent' ? 'إيجار' : 'بيع' }}
            <template v-if="a.payment"> · {{ paymentLabel(a.payment) }}</template>
            <template v-if="a.deposit_egp"> · {{ a.purpose === 'rent' ? 'تأمين' : 'مقدم' }} {{ formatPrice(a.deposit_egp) }} ج.م</template>
            <template v-if="a.furnished"> · مفروشة</template>
          </p>
        </article>
      </section>

      <section v-if="unit.lat !== null && unit.lng !== null" class="px-4">
        <div ref="mapEl" class="h-48 w-full overflow-hidden rounded-lg border border-outline-gray-2" />
        <p class="mt-1 text-xs text-ink-gray-5">المكان تقريبي.</p>
      </section>

      <!-- Contact bar for the selected advertiser (owner first). -->
      <footer v-if="selected && !selected.is_mine" class="fixed inset-x-0 bottom-0 z-[1000] border-t border-outline-gray-2 bg-surface-white p-3">
        <div class="mx-auto flex max-w-md flex-col gap-2">
          <ErrorMessage :message="contactError" />
          <div class="flex gap-2">
            <Button class="flex-1" variant="solid" theme="green" size="lg" :loading="contacting === 'whatsapp'" @click="reach('whatsapp')">
              واتساب
            </Button>
            <Button class="flex-1" variant="subtle" size="lg" :loading="contacting === 'call'" @click="reach('call')">
              اتصال
            </Button>
          </div>
          <p class="text-center text-xs text-ink-gray-5">هتتواصل مع {{ selected.display_name }} ({{ selected.role === 'owner' ? 'المالك' : 'سمسار' }})</p>
        </div>
      </footer>
    </template>
  </main>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button, ErrorMessage } from 'frappe-ui'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { ApiError } from '@/lib/api'
import { mediaUrl } from '@/lib/native'
import { AMENITIES, OPTIONS } from '@/lib/listing'
import {
  contact,
  formatNumber,
  formatPrice,
  getUnit,
  place,
  toggleFavorite,
  type Advertiser,
  type UnitDetail,
} from '@/lib/search'
import { session } from '@/lib/session'

const props = defineProps<{ name: string }>()
const route = useRoute()
const router = useRouter()

const unit = ref<UnitDetail | null>(null)
const loading = ref(true)
const error = ref('')
const saving = ref(false)
const selectedListing = ref<string | null>(null)
const contacting = ref<'call' | 'whatsapp' | null>(null)
const contactError = ref('')
const mapEl = ref<HTMLElement>()
let map: L.Map | null = null

const selected = computed<Advertiser | undefined>(
  () => unit.value?.advertisers.find((a) => a.listing === selectedListing.value) ?? unit.value?.advertisers[0],
)

const optionLabel = (field: string, v: string | null) => OPTIONS[field]?.find((o) => o.value === v)?.label ?? ''
const amenityLabel = (a: string) => AMENITIES.find((x) => x.value === a)?.label ?? a
const paymentLabel = (p: string) => optionLabel('payment', p)

function listingPrice(a: Advertiser) {
  return `${formatPrice(a.price_egp)} ج.م${a.purpose === 'rent' ? ' / شهر' : ''}`
}

const headlinePrice = computed(() => (selected.value ? listingPrice(selected.value) : ''))

const specs = computed(() => {
  const u = unit.value!
  const floor = u.floor === null ? '' : u.floor === 0 ? 'أرضي' : u.floor < 0 ? 'بدروم' : formatNumber(u.floor)
  return [
    { label: 'أوض نوم', value: formatNumber(u.bedrooms) },
    { label: 'حمامات', value: formatNumber(u.bathrooms) },
    { label: 'متر', value: formatNumber(u.area_sqm) },
    { label: 'الدور', value: floor },
    { label: 'التشطيب', value: optionLabel('finishing', u.finishing) },
    { label: 'النوع', value: optionLabel('property_type', u.property_type) },
  ].filter((s) => s.value !== '')
})

function back() {
  if (window.history.state?.back) router.back()
  else router.push({ name: 'Search' })
}

function requireLogin(): boolean {
  if (session.user) return true
  router.push({ name: 'Login', query: { next: route.fullPath } })
  return false
}

async function favorite() {
  if (!unit.value || !requireLogin()) return
  saving.value = true
  try {
    unit.value.is_favorite = (await toggleFavorite(unit.value.name)).favorite
  } finally {
    saving.value = false
  }
}

async function reach(channel: 'call' | 'whatsapp') {
  if (!selected.value || !requireLogin()) return
  contacting.value = channel
  contactError.value = ''
  try {
    const res = await contact(selected.value.listing, channel)
    window.location.href = channel === 'whatsapp' ? res.whatsapp_url : res.tel_url
  } catch (e) {
    contactError.value = e instanceof ApiError ? e.message : 'حصلت مشكلة. جرّب تاني.'
  } finally {
    contacting.value = null
  }
}

function drawMap() {
  const u = unit.value
  if (!u || u.lat === null || u.lng === null || !mapEl.value) return
  map?.remove()
  map = L.map(mapEl.value, { zoomControl: false, dragging: false, scrollWheelZoom: false }).setView([u.lat, u.lng], 15)
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, attribution: '&copy; OpenStreetMap' }).addTo(map)
  L.circle([u.lat, u.lng], { radius: 150, color: '#171717', weight: 1, fillOpacity: 0.15 }).addTo(map)
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    unit.value = await getUnit(props.name)
    selectedListing.value = unit.value.advertisers[0]?.listing ?? null
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'حصلت مشكلة. جرّب تاني.'
  } finally {
    loading.value = false
  }
  await nextTick()
  drawMap()
}

watch(() => props.name, load, { immediate: true })
onBeforeUnmount(() => map?.remove())
</script>
