<template>
  <main class="mx-auto flex min-h-screen max-w-2xl flex-col gap-4 p-4">
    <header class="flex items-center justify-between">
      <RouterLink to="/" class="text-sm text-ink-gray-5">→ الرئيسية</RouterLink>
      <div class="flex rounded-lg bg-surface-gray-2 p-0.5 text-sm">
        <button
          v-for="v in views"
          :key="v.value"
          type="button"
          class="rounded-md px-3 py-1"
          :class="view === v.value ? 'bg-surface-white font-medium text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'"
          @click="setView(v.value)"
        >
          {{ v.label }}
        </button>
      </div>
    </header>

    <SearchBox />

    <section class="flex flex-col gap-3 rounded-lg border border-outline-gray-2 p-3">
      <div class="grid grid-cols-3 gap-2">
        <button
          v-for="p in purposes"
          :key="p.value"
          type="button"
          class="rounded-lg border p-2 text-center text-sm font-medium"
          :class="draft.purpose === p.value ? 'border-outline-gray-5 bg-surface-gray-3 text-ink-gray-9' : 'border-outline-gray-2 text-ink-gray-7'"
          @click="draft.purpose = p.value; apply()"
        >
          {{ p.label }}
        </button>
      </div>
      <button type="button" class="text-start text-sm text-ink-gray-7 underline" @click="showFilters = !showFilters">
        {{ showFilters ? 'اخفي الفلاتر' : `فلاتر${activeCount ? ` (${activeCount})` : ''}` }}
      </button>
      <form v-if="showFilters" class="grid grid-cols-2 gap-3" @submit.prevent="apply">
        <FormControl v-model="draft.districts" class="col-span-2" label="المناطق (افصل بينهم بفاصلة)" placeholder="التجمع الخامس، الرحاب" />
        <FormControl v-model="draft.price_min" type="number" label="أقل سعر" inputmode="numeric" />
        <FormControl v-model="draft.price_max" type="number" label="أقصى سعر" inputmode="numeric" />
        <FormControl v-model="draft.bedrooms_min" type="select" label="أوض النوم (على الأقل)" :options="roomOptions" />
        <FormControl v-model="draft.area_min" type="number" label="أقل مساحة (متر)" inputmode="numeric" />
        <FormControl v-model="draft.finishing" type="select" label="التشطيب" :options="finishingOptions" />
        <FormControl v-model="draft.furnished" type="select" label="الفرش" :options="furnishedOptions" />
        <div class="col-span-2 flex gap-2">
          <Button type="submit" variant="solid" class="flex-1">طبّق</Button>
          <Button type="button" variant="ghost" @click="reset">امسح الفلاتر</Button>
        </div>
      </form>
      <p v-if="summary" class="text-sm text-ink-gray-6">{{ summary }}</p>
    </section>

    <div class="flex items-center justify-between text-sm">
      <span class="text-ink-gray-6">
        <template v-if="loading && !results.length">بندوّر...</template>
        <template v-else>{{ formatNumber(total) }} شقة</template>
      </span>
      <label class="flex items-center gap-2 text-ink-gray-7">
        رتّب
        <select v-model="sort" class="rounded border-outline-gray-2 py-1 text-sm" @change="changeSort">
          <option value="newest">الأحدث</option>
          <option value="cheapest">الأرخص</option>
          <option value="nearest">الأقرب</option>
        </select>
      </label>
    </div>
    <ErrorMessage :message="error" />

    <ResultsMap
      v-if="view === 'map'"
      :units="results"
      :purpose="filters.purpose"
      :bbox="bbox"
      @bbox="onBbox"
    />

    <ul v-else class="flex flex-col gap-2">
      <li v-for="u in results" :key="u.name"><UnitCardItem :unit="u" :purpose="filters.purpose" /></li>
    </ul>

    <Button v-if="view === 'list' && page < pages" variant="subtle" :loading="loading" @click="more">حمّل أكتر</Button>

    <section v-if="!loading && !error && !results.length" class="flex flex-col gap-3 rounded-lg bg-surface-gray-1 p-4 text-center">
      <p class="font-medium text-ink-gray-8">ملقيناش شقة مناسبة.</p>
      <p class="text-sm text-ink-gray-6">جرّب توسّع البحث، أو خلّي فريقنا يدوّرلك.</p>
      <!-- دوّرلي is Phase 5 (PRD FR-3); the button is here so the journey is visible. -->
      <Button variant="solid" disabled>دوّرلي (قريب)</Button>
    </section>
  </main>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter, type LocationQuery } from 'vue-router'
import { Button, ErrorMessage, FormControl } from 'frappe-ui'
import ResultsMap from '@/components/ResultsMap.vue'
import SearchBox from '@/components/SearchBox.vue'
import UnitCardItem from '@/components/UnitCardItem.vue'
import { ApiError } from '@/lib/api'
import { OPTIONS } from '@/lib/listing'
import { FILTER_KEYS, formatNumber, searchUnits, type Filters, type Sort, type UnitCard } from '@/lib/search'

const route = useRoute()
const router = useRouter()

const views = [
  { value: 'list', label: 'قائمة' },
  { value: 'map', label: 'خريطة' },
] as const
const purposes = [
  { value: undefined, label: 'الكل' },
  { value: 'rent', label: 'إيجار' },
  { value: 'sale', label: 'بيع' },
] as const
const roomOptions = [{ label: 'أي عدد', value: '' }, ...[1, 2, 3, 4, 5].map((n) => ({ label: `${n}+`, value: String(n) }))]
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
    here = await new Promise((resolve) =>
      navigator.geolocation
        ? navigator.geolocation.getCurrentPosition(
            (p) => resolve({ lat: p.coords.latitude, lng: p.coords.longitude }),
            () => resolve(null),
            { timeout: 10000 },
          )
        : resolve(null),
    )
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
