<template>
  <div class="flex flex-col gap-2">
    <!-- Leaflet adds its own classes to the inner div, so reactive classes live on the wrapper. -->
    <div class="overflow-hidden rounded-lg border" :class="invalid ? 'border-outline-red-3' : 'border-outline-gray-2'">
      <div ref="el" class="h-64 w-full" />
    </div>
    <div class="flex items-center justify-between text-sm">
      <span :class="invalid ? 'text-ink-red-4' : 'text-ink-gray-5'">
        {{ modelValue ? 'تقدر تسحب الدبوس لمكان الشقة بالظبط.' : 'دوس على الخريطة مكان الشقة.' }}
      </span>
      <button type="button" class="text-ink-gray-7 underline" :disabled="locating" @click="locate">
        {{ locating ? 'بندوّر...' : 'أنا في الشقة دلوقتي' }}
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'

export interface LatLng {
  lat: number
  lng: number
}

const props = defineProps<{ modelValue: LatLng | null; invalid?: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [LatLng] }>()

// A neutral start view over Greater Cairo; the launch area isn't decided yet (PRD open questions).
const DEFAULT_VIEW: [number, number] = [30.0444, 31.2357]
const pinIcon = L.divIcon({
  className: '',
  html: '<div style="width:22px;height:22px;border-radius:50% 50% 50% 0;background:#171717;transform:rotate(-45deg);border:3px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.4)"></div>',
  iconSize: [22, 22],
  iconAnchor: [11, 22],
})

const el = ref<HTMLElement>()
const locating = ref(false)
let map: L.Map | null = null
let marker: L.Marker | null = null

function place(p: LatLng, pan = false) {
  if (!map) return
  if (!marker) {
    marker = L.marker([p.lat, p.lng], { draggable: true, icon: pinIcon }).addTo(map)
    marker.on('dragend', () => {
      const ll = marker!.getLatLng()
      emit('update:modelValue', { lat: ll.lat, lng: ll.lng })
    })
  } else {
    marker.setLatLng([p.lat, p.lng])
  }
  if (pan) map.setView([p.lat, p.lng], Math.max(map.getZoom(), 16))
}

function locate() {
  if (!navigator.geolocation) return
  locating.value = true
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      locating.value = false
      const p = { lat: pos.coords.latitude, lng: pos.coords.longitude }
      emit('update:modelValue', p)
      place(p, true)
    },
    () => (locating.value = false),
    { enableHighAccuracy: true, timeout: 10000 },
  )
}

onMounted(() => {
  map = L.map(el.value!, { zoomControl: true }).setView(
    props.modelValue ? [props.modelValue.lat, props.modelValue.lng] : DEFAULT_VIEW,
    props.modelValue ? 16 : 11,
  )
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; OpenStreetMap',
  }).addTo(map)
  if (props.modelValue) place(props.modelValue)
  map.on('click', (e: L.LeafletMouseEvent) => {
    const p = { lat: e.latlng.lat, lng: e.latlng.lng }
    emit('update:modelValue', p)
    place(p)
  })
})

watch(
  () => props.modelValue,
  (p) => p && place(p),
)

onBeforeUnmount(() => {
  map?.remove()
  map = null
})
</script>
