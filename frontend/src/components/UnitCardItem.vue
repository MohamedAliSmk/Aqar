<template>
  <RouterLink
    :to="{ name: 'Unit', params: { name: unit.name } }"
    class="flex gap-3 rounded-lg border border-outline-gray-2 p-2 hover:bg-surface-gray-1"
  >
    <img v-if="unit.cover" :src="mediaUrl(unit.cover)" class="h-24 w-28 shrink-0 rounded object-cover" alt="" loading="lazy" />
    <div v-else class="h-24 w-28 shrink-0 rounded bg-surface-gray-2" />
    <div class="flex min-w-0 flex-1 flex-col gap-1">
      <p class="font-bold text-ink-gray-9">{{ cardPrice(unit, purpose) }}</p>
      <p class="truncate text-sm text-ink-gray-8">{{ unit.title }}</p>
      <p class="truncate text-sm text-ink-gray-5">{{ place(unit) }}</p>
      <p class="flex flex-wrap gap-x-2 text-xs text-ink-gray-6">
        <span v-if="unit.bedrooms !== null">{{ formatNumber(unit.bedrooms) }} أوض</span>
        <span v-if="unit.bathrooms">{{ formatNumber(unit.bathrooms) }} حمام</span>
        <span v-if="unit.area_sqm">{{ formatNumber(unit.area_sqm) }} م²</span>
        <span v-if="unit.furnished">مفروشة</span>
      </p>
      <p class="flex gap-1 text-xs">
        <span v-if="unit.has_owner" class="rounded bg-surface-green-2 px-1.5 text-ink-green-7">من المالك</span>
        <span v-if="unit.listings_count > 1" class="rounded bg-surface-gray-2 px-1.5 text-ink-gray-7">
          {{ formatNumber(unit.listings_count) }} معلنين
        </span>
      </p>
    </div>
  </RouterLink>
</template>

<script setup lang="ts">
import type { Purpose } from '@/lib/listing'
import { mediaUrl } from '@/lib/native'
import { cardPrice, formatNumber, place, type UnitCard } from '@/lib/search'

defineProps<{ unit: UnitCard; purpose?: Purpose }>()
</script>
