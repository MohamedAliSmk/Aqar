<template>
  <div class="min-h-screen">
    <!-- Sticky search bar: text/voice, filters, purpose, list or map. -->
    <div class="sticky top-0 z-30 border-b border-sand-100 bg-sand-50/95 backdrop-blur-md" style="padding-top: env(safe-area-inset-top)">
      <div class="mx-auto flex max-w-5xl flex-col gap-3 px-4 py-3">
        <div class="flex items-start gap-2">
          <SearchBox compact class="min-w-0 flex-1" placeholder="دوّر بالمنطقة أو اكتب طلبك" />
          <button
            type="button"
            class="btn btn-outline relative h-12 w-12 shrink-0 px-0"
            aria-label="الفلاتر"
            @click="showFilters = true"
          >
            <SlidersHorizontal class="h-5 w-5" />
            <span v-if="activeCount" class="absolute -end-1 -top-1 flex h-5 min-w-5 items-center justify-center rounded-full bg-accent-500 px-1 text-[11px] font-bold text-white">
              {{ formatNumber(activeCount) }}
            </span>
          </button>
        </div>
        <div class="flex items-center justify-between gap-2">
          <div class="segmented">
            <button
              v-for="p in purposes"
              :key="p.label"
              type="button"
              :aria-pressed="draft.purpose === p.value"
              @click="draft.purpose = p.value; apply()"
            >
              {{ p.label }}
            </button>
          </div>
          <div class="segmented">
            <button v-for="v in views" :key="v.value" type="button" :aria-pressed="view === v.value" :aria-label="v.label" @click="setView(v.value)">
              <component :is="v.icon" class="h-4 w-4" /><span class="hidden sm:inline">{{ v.label }}</span>
            </button>
          </div>
        </div>
      </div>
    </div>

    <main class="page-wide flex flex-col gap-4 pt-4">
      <div class="flex items-center justify-between gap-3">
        <div class="flex min-w-0 flex-col">
          <p class="font-display text-lead font-bold text-sand-900">
            <template v-if="loading && !results.length">بندوّر...</template>
            <template v-else>{{ formatNumber(total) }} شقة</template>
          </p>
          <p v-if="summary" class="truncate text-small text-sand-500">{{ summary }}</p>
        </div>
        <label class="flex shrink-0 items-center gap-1.5 text-small text-sand-600">
          <ArrowDownUp class="h-4 w-4" />
          <select v-model="sort" class="h-9 rounded-lg border-sand-200 bg-white py-0 pe-8 ps-3 text-small focus:border-brand-500 focus:ring-brand-500/20" aria-label="رتّب" @change="changeSort">
            <option value="newest">الأحدث</option>
            <option value="cheapest">الأرخص</option>
            <option value="nearest">الأقرب</option>
          </select>
        </label>
      </div>
      <FormError :message="error" />

      <ResultsMap v-if="view === 'map'" :units="results" :purpose="filters.purpose" :bbox="bbox" @bbox="onBbox" />

      <template v-else>
        <div v-if="loading && !results.length" class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Skeleton v-for="i in 6" :key="i" class="h-80" />
        </div>
        <ul v-else class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <li v-for="u in results" :key="u.name" class="animate-fade-up"><UnitCardItem :unit="u" :purpose="filters.purpose" /></li>
        </ul>
      </template>

      <UiButton v-if="view === 'list' && page < pages" variant="outline" class="mx-auto w-full max-w-xs" :loading="loading" @click="more">حمّل أكتر</UiButton>

      <!-- Nothing found: offer دوّرلي (PRD journey 2, step 4). -->
      <section v-if="!loading && !error && !results.length" class="card overflow-hidden">
        <EmptyState :icon="SearchX" title="ملقيناش شقة مناسبة" text="جرّب توسّع البحث أو تشيل فلتر، أو خلّي فريقنا يدوّرلك ويبعتلك ترشيحات.">
          <UiButton variant="accent" size="lg" block @click="router.push({ name: 'DawarlyNew', query: { ...filters } })">
            <template #icon><Radar class="h-5 w-5" /></template>
            دوّرلي
          </UiButton>
          <UiButton v-if="activeCount" variant="ghost" block @click="reset">امسح الفلاتر</UiButton>
        </EmptyState>
      </section>
    </main>

    <!-- Filters -->
    <BottomSheet :open="showFilters" title="الفلاتر" @close="showFilters = false">
      <form id="filters" class="flex flex-col gap-6 pt-2" @submit.prevent="apply">
        <div class="field">
          <label class="field-label" for="f-districts">المناطق</label>
          <input id="f-districts" v-model="draft.districts" class="input" placeholder="التجمع الخامس، الرحاب" />
          <span class="field-hint">افصل بين المناطق بفاصلة.</span>
        </div>
        <div class="field">
          <span class="field-label">السعر (جنيه)</span>
          <div class="grid grid-cols-2 gap-3">
            <input v-model="draft.price_min" class="input" type="number" inputmode="numeric" placeholder="من" aria-label="أقل سعر" dir="ltr" />
            <input v-model="draft.price_max" class="input" type="number" inputmode="numeric" placeholder="لحد" aria-label="أقصى سعر" dir="ltr" />
          </div>
        </div>
        <div class="field">
          <span class="field-label">أوض النوم (على الأقل)</span>
          <div class="flex flex-wrap gap-2">
            <button
              v-for="o in roomOptions"
              :key="o.value"
              type="button"
              class="toggle-pill min-w-12 justify-center"
              :aria-pressed="(draft.bedrooms_min ?? '') === o.value"
              @click="draft.bedrooms_min = o.value"
            >
              {{ o.label }}
            </button>
          </div>
        </div>
        <div class="field">
          <label class="field-label" for="f-area">أقل مساحة (متر)</label>
          <input id="f-area" v-model="draft.area_min" class="input" type="number" inputmode="numeric" dir="ltr" placeholder="مثلًا 120" />
        </div>
        <div class="field">
          <span class="field-label">التشطيب</span>
          <div class="flex flex-wrap gap-2">
            <button
              v-for="o in finishingOptions"
              :key="o.value"
              type="button"
              class="toggle-pill"
              :aria-pressed="(draft.finishing ?? '') === o.value"
              @click="draft.finishing = o.value"
            >
              {{ o.label }}
            </button>
          </div>
        </div>
        <div class="field">
          <span class="field-label">الفرش</span>
          <div class="segmented w-full">
            <button
              v-for="o in furnishedOptions"
              :key="o.value"
              type="button"
              :aria-pressed="(draft.furnished ?? '') === o.value"
              @click="draft.furnished = o.value"
            >
              {{ o.label }}
            </button>
          </div>
        </div>
      </form>
      <template #footer>
        <div class="flex gap-2">
          <UiButton type="submit" form="filters" class="flex-1" @click="apply">اعرض النتايج</UiButton>
          <UiButton variant="ghost" @click="reset">امسح</UiButton>
        </div>
      </template>
    </BottomSheet>
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter, type LocationQuery } from 'vue-router'
import { ArrowDownUp, List, Map as MapIcon, Radar, SearchX, SlidersHorizontal } from 'lucide-vue-next'
import ResultsMap from '@/components/ResultsMap.vue'
import SearchBox from '@/components/SearchBox.vue'
import UnitCardItem from '@/components/UnitCardItem.vue'
import BottomSheet from '@/components/ui/BottomSheet.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import FormError from '@/components/ui/FormError.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import UiButton from '@/components/ui/UiButton.vue'
import { ApiError } from '@/lib/api'
import { OPTIONS } from '@/lib/listing'
import { FILTER_KEYS, formatNumber, searchUnits, type Filters, type Sort, type UnitCard } from '@/lib/search'
import { currentPosition } from '@/lib/native'

const route = useRoute()
const router = useRouter()

const views = [
  { value: 'list', label: 'قائمة', icon: List },
  { value: 'map', label: 'خريطة', icon: MapIcon },
] as const
const purposes = [
  { value: undefined, label: 'الكل' },
  { value: 'rent', label: 'إيجار' },
  { value: 'sale', label: 'بيع' },
] as const
const roomOptions = [{ label: 'أي عدد', value: '' }, ...[1, 2, 3, 4, 5].map((n) => ({ label: `${formatNumber(n)}+`, value: String(n) }))]
const finishingOptions = [{ label: 'أي تشطيب', value: '' }, ...OPTIONS.finishing]
const furnishedOptions = [
  { label: 'مش فارقة', value: '' },
  { label: 'مفروشة', value: '1' },
  { label: 'فاضية', value: '0' },
]

const MAP_PAGE_SIZE = 100
const LIST_PAGE_SIZE = 20

function fromQuery(q: LocationQuery): Filters {
  const out: Record<string, string> = {}
  for (const k of FILTER_KEYS) {
    const v = q[k]
    if (typeof v === 'string' && v !== '') out[k] = v
  }
  return out as Filters
}

const filters = computed(() => fromQuery(route.query))
const view = computed<'list' | 'map'>(() => (route.query.view === 'map' ? 'map' : 'list'))
const bbox = computed(() => (typeof route.query.bbox === 'string' ? route.query.bbox : undefined))
const sort = ref<Sort>(filters.value.sort ?? 'newest')

// Editable copy of the filters; applied to the URL on "طبّق".
const draft = reactive<Filters>({})
const showFilters = ref(false)
const results = ref<UnitCard[]>([])
const total = ref(0)
const page = ref(1)
const pages = ref(0)
const loading = ref(false)
const error = ref('')

const activeCount = computed(
  () => FILTER_KEYS.filter((k) => !['purpose', 'sort', 'q'].includes(k) && filters.value[k]).length,
)
const summary = computed(() => {
  const f = filters.value
  const parts: string[] = []
  if (f.districts) parts.push(f.districts.split(',').join('، '))
  if (f.bedrooms_min) parts.push(f.bedrooms_max === f.bedrooms_min ? `${f.bedrooms_min} أوض` : `${f.bedrooms_min}+ أوض`)
  if (f.price_max) parts.push(`لحد ${formatNumber(Number(f.price_max))} ج.م`)
  if (f.q) parts.push(`"${f.q}"`)
  return parts.join(' · ')
})

function syncDraft() {
  for (const k of FILTER_KEYS) (draft as Record<string, unknown>)[k] = filters.value[k] ?? ''
  draft.purpose = filters.value.purpose
  draft.districts = (filters.value.districts ?? '').split(',').join('، ')
}

function push(next: Partial<Filters> & { view?: string; bbox?: string }) {
  const query: Record<string, string> = {}
  for (const [k, v] of Object.entries({ ...route.query, ...next })) {
    if (typeof v === 'string' && v !== '') query[k] = v
  }
  router.push({ name: 'Search', query })
}

function apply() {
  const districts = (draft.districts ?? '')
    .split(/[,،]/)
    .map((d) => d.trim())
    .filter(Boolean)
    .join(',')
  const next: Record<string, string> = {}
  for (const k of FILTER_KEYS) next[k] = ((draft as Record<string, string | undefined>)[k] ?? '') as string
  next.districts = districts
  next.purpose = draft.purpose ?? ''
  next.sort = sort.value
  showFilters.value = false
  push(next)
}

function reset() {
  for (const k of FILTER_KEYS) (draft as Record<string, unknown>)[k] = ''
  apply()
}

function setView(v: 'list' | 'map') {
  push({ view: v === 'map' ? 'map' : '' })
}

function onBbox(b: string) {
  push({ bbox: b })
}

let here: { lat: number; lng: number } | null = null

async function changeSort() {
  if (sort.value === 'nearest' && !here && !bbox.value) {
    here = await currentPosition()
    if (!here) {
      error.value = 'محتاجين مكانك عشان نرتب بالأقرب، أو حرّك الخريطة ودوّر في المنطقة.'
      sort.value = filters.value.sort ?? 'newest'
      return
    }
  }
  push({ sort: sort.value })
}

async function load(reset = true) {
  loading.value = true
  error.value = ''
  try {
    const res = await searchUnits({
      ...filters.value,
      bbox: bbox.value,
      lat: sort.value === 'nearest' ? here?.lat : undefined,
      lng: sort.value === 'nearest' ? here?.lng : undefined,
      page: reset ? 1 : page.value + 1,
      page_size: view.value === 'map' ? MAP_PAGE_SIZE : LIST_PAGE_SIZE,
    })
    results.value = reset ? res.results : [...results.value, ...res.results]
    total.value = res.total
    page.value = res.page
    pages.value = res.pages
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'حصلت مشكلة. جرّب تاني.'
    if (reset) results.value = []
  } finally {
    loading.value = false
  }
}

function more() {
  load(false)
}

watch(
  () => route.fullPath,
  () => {
    if (route.name !== 'Search') return
    sort.value = filters.value.sort ?? 'newest'
    syncDraft()
    load()
  },
  { immediate: true },
)
</script>
