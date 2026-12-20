<template>
  <div class="min-h-screen pb-40 md:pb-16">
    <AppHeader wide :back="{ name: 'Search' }" :transparent="!!unit && !!unit.images.length" class="!fixed inset-x-0 md:!sticky">
      <template #actions>
        <button
          v-if="unit"
          type="button"
          class="flex h-10 items-center gap-1.5 rounded-full bg-white/90 px-3 text-small font-semibold shadow-card transition hover:bg-white"
          :class="unit.is_favorite ? 'text-red-600' : 'text-sand-800'"
          :disabled="saving"
          :aria-pressed="unit.is_favorite"
          @click="favorite"
        >
          <Heart class="h-5 w-5" :fill="unit.is_favorite ? 'currentColor' : 'none'" />
          {{ unit.is_favorite ? 'في المفضلة' : 'احفظ' }}
        </button>
      </template>
    </AppHeader>

    <div v-if="loading" class="mx-auto flex max-w-lg flex-col gap-4 px-4 pt-16">
      <Skeleton class="h-72" />
      <Skeleton class="h-8 w-1/2" />
      <Skeleton class="h-24" />
    </div>
    <div v-else-if="error" class="mx-auto max-w-lg px-4 pt-20">
      <EmptyState :icon="SearchX" :title="error">
        <UiButton variant="soft" @click="router.push({ name: 'Search' })">دوّر على شقق تانية</UiButton>
      </EmptyState>
    </div>

    <template v-else-if="unit">
      <!-- Gallery: swipe on phones. -->
      <div class="relative mx-auto max-w-3xl md:mt-4 md:px-4">
        <div ref="gallery" class="no-scrollbar flex snap-x snap-mandatory overflow-x-auto md:rounded-3xl" dir="ltr" @scroll.passive="onGalleryScroll">
          <img
            v-for="(src, i) in unit.images"
            :key="src"
            :src="mediaUrl(src)"
            :alt="`صورة ${i + 1}`"
            class="h-80 w-full shrink-0 snap-center bg-sand-100 object-cover md:h-[420px]"
            :loading="i > 1 ? 'lazy' : 'eager'"
          />
          <CoverImage v-if="!unit.images.length" :src="null" class="h-56 w-full pt-14" />
        </div>
        <span v-if="unit.images.length > 1" class="absolute bottom-10 end-4 chip bg-sand-900/70 px-3 py-1 text-white backdrop-blur md:bottom-4 md:end-8">
          <Images class="h-3.5 w-3.5" />{{ formatNumber(slide + 1) }} / {{ formatNumber(unit.images.length) }}
        </span>
      </div>

      <main class="relative mx-auto -mt-6 flex max-w-3xl flex-col gap-4 rounded-t-3xl bg-sand-50 px-4 pt-6 md:mt-0">
        <section class="flex flex-col gap-2">
          <div class="flex flex-wrap items-center gap-2">
            <span class="chip chip-brand">{{ selected?.purpose === 'sale' ? 'للبيع' : 'للإيجار' }}</span>
            <span v-if="selected?.role === 'owner'" class="chip chip-neutral"><ShieldCheck class="h-3.5 w-3.5" />من المالك</span>
            <span v-if="selected?.furnished" class="chip chip-neutral"><Sofa class="h-3.5 w-3.5" />مفروشة</span>
          </div>
          <p class="font-display text-h1 text-sand-900">{{ headlinePrice }}</p>
          <h1 class="text-lead font-medium text-sand-800">{{ unit.title }}</h1>
          <p class="flex items-center gap-1.5 text-small text-sand-500"><MapPin class="h-4 w-4" />{{ place(unit) }}</p>
        </section>

        <section class="card grid grid-cols-3 gap-y-4 p-4">
          <div v-for="s in specs" :key="s.label" class="flex flex-col items-center gap-1 text-center">
            <component :is="s.icon" class="h-5 w-5 text-brand-600" stroke-width="1.8" />
            <span class="text-body font-semibold text-sand-900">{{ s.value }}</span>
            <span class="text-cap text-sand-500">{{ s.label }}</span>
          </div>
        </section>

        <section v-if="unit.amenities.length" class="flex flex-col gap-2">
          <h2 class="section-title">المميزات</h2>
          <div class="flex flex-wrap gap-2">
            <span v-for="a in unit.amenities" :key="a" class="inline-flex items-center gap-1.5 rounded-full bg-white px-3 py-1.5 text-small text-sand-700 ring-1 ring-sand-100">
              <Check class="h-4 w-4 text-brand-600" />{{ amenityLabel(a) }}
            </span>
          </div>
        </section>

        <section v-if="unit.description" class="flex flex-col gap-2">
          <h2 class="section-title">عن الشقة</h2>
          <p class="whitespace-pre-line leading-relaxed text-sand-700">{{ unit.description }}</p>
        </section>

        <!-- One unit, many advertisers (owner first). Pick who to contact. -->
        <section class="flex flex-col gap-2">
          <h2 class="section-title">
            {{ unit.advertisers.length > 1 ? `${formatNumber(unit.advertisers.length)} معلنين على الشقة دي` : 'المعلن' }}
          </h2>
          <p v-if="unit.advertisers.length > 1" class="-mt-1 text-small text-sand-500">اختار تتواصل مع مين.</p>
          <button
            v-for="a in unit.advertisers"
            :key="a.listing"
            type="button"
            class="flex items-center gap-3 rounded-2xl bg-white p-3.5 text-start ring-1 transition"
            :class="a.listing === selected?.listing ? 'ring-2 ring-brand-600' : 'ring-sand-100 hover:ring-sand-200'"
            :aria-pressed="a.listing === selected?.listing"
            @click="selectedListing = a.listing"
          >
            <span
              class="flex h-11 w-11 shrink-0 items-center justify-center rounded-full font-display text-lead font-bold"
              :class="a.role === 'owner' ? 'bg-brand-50 text-brand-700' : 'bg-sand-100 text-sand-700'"
            >
              {{ a.display_name.slice(0, 1) }}
            </span>
            <span class="flex min-w-0 flex-1 flex-col gap-0.5">
              <span class="flex items-center gap-1.5 font-semibold text-sand-900">
                {{ a.display_name }}
                <span class="chip" :class="a.role === 'owner' ? 'chip-brand' : 'chip-neutral'">{{ a.role === 'owner' ? 'المالك' : 'سمسار' }}</span>
                <span v-if="a.is_mine" class="text-cap text-sand-500">(إعلانك)</span>
              </span>
              <span class="truncate text-cap text-sand-500">
                {{ a.purpose === 'rent' ? 'إيجار' : 'بيع' }}
                <template v-if="a.payment"> · {{ paymentLabel(a.payment) }}</template>
                <template v-if="a.deposit_egp"> · {{ a.purpose === 'rent' ? 'تأمين' : 'مقدم' }} {{ formatPrice(a.deposit_egp) }} ج.م</template>
                <template v-if="a.furnished"> · مفروشة</template>
              </span>
            </span>
            <span class="shrink-0 font-display font-bold text-sand-900">{{ listingPrice(a) }}</span>
          </button>
        </section>

        <section v-if="unit.lat !== null && unit.lng !== null" class="flex flex-col gap-2">
          <h2 class="section-title">المكان</h2>
          <div ref="mapEl" class="h-48 w-full overflow-hidden rounded-2xl ring-1 ring-sand-100" />
          <p class="text-cap text-sand-500">المكان تقريبي، والعنوان بالظبط مع المعلن.</p>
        </section>
      </main>

      <!-- Contact bar for the selected advertiser (owner first). -->
      <footer
        v-if="selected && !selected.is_mine"
        class="fixed inset-x-0 bottom-0 z-[1000] border-t border-sand-100 bg-white/95 backdrop-blur-md"
        style="padding-bottom: max(0.75rem, env(safe-area-inset-bottom))"
      >
        <div class="mx-auto flex max-w-3xl flex-col gap-2 px-4 pt-3">
          <FormError :message="contactError" />
          <div class="flex items-center gap-2">
            <div class="hidden min-w-0 flex-1 flex-col sm:flex">
              <span class="font-display font-bold text-sand-900">{{ headlinePrice }}</span>
              <span class="truncate text-cap text-sand-500">هتتواصل مع {{ selected.display_name }} ({{ selected.role === 'owner' ? 'المالك' : 'سمسار' }})</span>
            </div>
            <UiButton variant="whatsapp" size="lg" class="flex-1 sm:flex-none" :loading="contacting === 'whatsapp'" @click="reach('whatsapp')">
              <template #icon><MessageCircle class="h-5 w-5" /></template>
              واتساب
            </UiButton>
            <UiButton variant="outline" size="lg" class="flex-1 sm:flex-none" :loading="contacting === 'call'" @click="reach('call')">
              <template #icon><Phone class="h-5 w-5" /></template>
              اتصال
            </UiButton>
          </div>
          <p class="text-center text-cap text-sand-500 sm:hidden">هتتواصل مع {{ selected.display_name }} ({{ selected.role === 'owner' ? 'المالك' : 'سمسار' }})</p>
        </div>
      </footer>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Bath, BedDouble, Building2, Check, Heart, Images, Layers, MapPin, MessageCircle, PaintRoller, Phone, Ruler, SearchX, ShieldCheck, Sofa } from 'lucide-vue-next'
import AppHeader from '@/components/ui/AppHeader.vue'
import CoverImage from '@/components/ui/CoverImage.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import FormError from '@/components/ui/FormError.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import UiButton from '@/components/ui/UiButton.vue'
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
    { label: 'أوض نوم', value: formatNumber(u.bedrooms), icon: BedDouble },
    { label: 'حمامات', value: formatNumber(u.bathrooms), icon: Bath },
    { label: 'متر مربع', value: formatNumber(u.area_sqm), icon: Ruler },
    { label: 'الدور', value: floor, icon: Layers },
    { label: 'التشطيب', value: optionLabel('finishing', u.finishing), icon: PaintRoller },
    { label: 'النوع', value: optionLabel('property_type', u.property_type), icon: Building2 },
  ].filter((s) => s.value !== '')
})

const gallery = ref<HTMLElement>()
const slide = ref(0)
function onGalleryScroll() {
  const el = gallery.value
  if (el) slide.value = Math.round(Math.abs(el.scrollLeft) / el.clientWidth)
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
  L.circle([u.lat, u.lng], { radius: 150, color: '#13614b', weight: 2, fillColor: '#259671', fillOpacity: 0.2 }).addTo(map)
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
