<template>
  <div class="relative overflow-hidden rounded-lg border border-outline-gray-2">
    <div ref="el" class="h-[60vh] w-full" />
    <button
      v-if="moved"
      type="button"
      class="absolute left-1/2 top-3 z-[1000] -translate-x-1/2 rounded-full bg-surface-gray-9 px-4 py-1.5 text-sm text-ink-white shadow"
      @click="searchHere"
    >
      دوّر في المنطقة دي
    </button>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import type { Purpose } from '@/lib/listing'
import { formatPrice, type UnitCard } from '@/lib/search'

const props = defineProps<{ units: UnitCard[]; purpose?: Purpose; bbox?: string }>()
const emit = defineEmits<{ bbox: [string] }>()
const router = useRouter()

// A neutral start view over Greater Cairo; the launch area isn't decided yet (PRD open questions).
const DEFAULT_VIEW: [number, number] = [30.0444, 31.2357]

const el = ref<HTMLElement>()
const moved = ref(false)
let map: L.Map | null = null
let layer: L.LayerGroup | null = null
let programmatic = false

function priceOf(u: UnitCard) {
  const n = props.purpose === 'sale' ? u.sale_price : props.purpose === 'rent' ? u.rent_price : u.rent_price ?? u.sale_price
  return formatPrice(n) || '؟'
}

function escape(s: string) {
  return s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`)
}

function draw(fit: boolean) {
  if (!map || !layer) return
  layer.clearLayers()
  const points: L.LatLngExpression[] = []
  for (const u of props.units) {
    if (u.lat === null || u.lng === null) continue
    const icon = L.divIcon({
      className: '',
      html: `<div style="transform:translate(-50%,-100%);display:inline-block;white-space:nowrap;background:#171717;color:#fff;border-radius:999px;padding:2px 8px;font:600 12px 'IBM Plex Sans Arabic',sans-serif;box-shadow:0 1px 4px rgba(0,0,0,.35)">${escape(priceOf(u))}</div>`,
      iconSize: [0, 0],
    })
    L.marker([u.lat, u.lng], { icon })
      .on('click', () => router.push({ name: 'Unit', params: { name: u.name } }))
      .addTo(layer)
    points.push([u.lat, u.lng])
  }
  if (fit && points.length && !props.bbox) {
    programmatic = true
    map.fitBounds(L.latLngBounds(points), { padding: [40, 40], maxZoom: 15 })
  }
}

function searchHere() {
  if (!map) return
  const b = map.getBounds()
  const r = (n: number) => n.toFixed(5)
  moved.value = false
  emit('bbox', [b.getSouth(), b.getWest(), b.getNorth(), b.getEast()].map(r).join(','))
}

onMounted(() => {
  map = L.map(el.value!, { zoomControl: true }).setView(DEFAULT_VIEW, 11)
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; OpenStreetMap',
  }).addTo(map)
  if (props.bbox) {
    const [s, w, n, e] = props.bbox.split(',').map(Number)
    programmatic = true
    map.fitBounds([
      [s, w],
      [n, e],
    ])
  }
  layer = L.layerGroup().addTo(map)
  map.on('moveend', () => {
    if (programmatic) programmatic = false
    else moved.value = true
  })
  draw(true)
})

watch(
  () => props.units,
  () => draw(false),
)

onBeforeUnmount(() => {
  map?.remove()
  map = null
})
</script>
