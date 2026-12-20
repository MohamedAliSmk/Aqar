<template>
  <!-- Compact row: suggestions, small lists. -->
  <RouterLink
    v-if="layout === 'row'"
    :to="{ name: 'Unit', params: { name: unit.name } }"
    class="group flex gap-3 rounded-2xl bg-white p-2.5 shadow-card ring-1 ring-sand-900/[.04] transition hover:shadow-float"
  >
    <CoverImage :src="unit.cover" class="h-24 w-28 shrink-0 rounded-xl" />
    <div class="flex min-w-0 flex-1 flex-col justify-center gap-1">
      <p class="font-display text-lead font-bold text-sand-900">{{ price || 'السعر عند التواصل' }}</p>
      <p class="truncate text-small text-sand-800">{{ unit.title }}</p>
      <p class="flex items-center gap-1 truncate text-cap text-sand-500"><MapPin class="h-3.5 w-3.5 shrink-0" />{{ place(unit) }}</p>
      <Specs :unit="unit" class="text-cap" />
    </div>
  </RouterLink>

  <!-- Photo card: search results, home, favorites. -->
  <RouterLink
    v-else
    :to="{ name: 'Unit', params: { name: unit.name } }"
    class="group flex flex-col overflow-hidden rounded-2xl bg-white shadow-card ring-1 ring-sand-900/[.04] transition hover:-translate-y-0.5 hover:shadow-float"
  >
    <div class="relative aspect-[4/3] overflow-hidden">
      <CoverImage :src="unit.cover" class="h-full w-full transition duration-500 group-hover:scale-[1.03]" />
      <div class="absolute inset-x-0 top-0 flex flex-wrap gap-1.5 p-3">
        <span v-if="unit.has_owner" class="chip bg-white/95 text-brand-700 shadow-sm"><ShieldCheck class="h-3.5 w-3.5" />من المالك</span>
        <span v-if="unit.listings_count > 1" class="chip bg-white/95 text-sand-700 shadow-sm">
          <Users class="h-3.5 w-3.5" />{{ formatNumber(unit.listings_count) }} معلنين
        </span>
      </div>
      <span class="absolute bottom-3 start-3 chip bg-sand-900/75 px-3 py-1 text-small text-white backdrop-blur">
        {{ purposeLabel }}
      </span>
    </div>
    <div class="flex flex-col gap-1.5 p-4">
      <p class="font-display text-h3 font-bold text-sand-900">{{ price || 'السعر عند التواصل' }}</p>
      <p class="truncate text-body text-sand-800">{{ unit.title }}</p>
      <p class="flex items-center gap-1 truncate text-small text-sand-500"><MapPin class="h-4 w-4 shrink-0" />{{ place(unit) }}</p>
      <div class="divider my-1.5" />
      <Specs :unit="unit" class="text-small" />
    </div>
  </RouterLink>
</template>

<script setup lang="ts">
import { computed, defineComponent, h } from 'vue'
import { BedDouble, Bath, MapPin, Ruler, ShieldCheck, Sofa, Users } from 'lucide-vue-next'
import CoverImage from '@/components/ui/CoverImage.vue'
import type { Purpose } from '@/lib/listing'
import { cardPrice, formatNumber, place, type UnitCard } from '@/lib/search'

const props = withDefaults(defineProps<{ unit: UnitCard; purpose?: Purpose; layout?: 'card' | 'row' }>(), { layout: 'card' })

const price = computed(() => cardPrice(props.unit, props.purpose))
const purposeLabel = computed(() => {
  const p = props.purpose ? [props.purpose] : props.unit.purposes
  if (p.includes('rent') && p.includes('sale')) return 'إيجار وبيع'
  return p.includes('sale') ? 'للبيع' : 'للإيجار'
})

const Specs = defineComponent({
  props: { unit: { type: Object as () => UnitCard, required: true } },
  setup(p) {
    return () => {
      const u = p.unit
      const items: [typeof BedDouble, string][] = []
      if (u.bedrooms !== null) items.push([BedDouble, `${formatNumber(u.bedrooms)} أوض`])
      if (u.bathrooms) items.push([Bath, `${formatNumber(u.bathrooms)} حمام`])
      if (u.area_sqm) items.push([Ruler, `${formatNumber(u.area_sqm)} م²`])
      if (u.furnished) items.push([Sofa, 'مفروشة'])
      return h(
        'p',
        { class: 'flex flex-wrap items-center gap-x-3 gap-y-1 text-sand-600' },
        items.map(([icon, label]) =>
          h('span', { class: 'inline-flex items-center gap-1' }, [h(icon, { class: 'h-4 w-4 text-sand-400' }), label]),
        ),
      )
    }
  },
})
</script>
