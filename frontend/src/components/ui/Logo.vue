<template>
  <!-- App mark: a house whose door is a location pin. The name comes from App Settings. -->
  <span class="inline-flex items-center gap-2">
    <span class="flex items-center justify-center rounded-xl" :class="[box, light ? 'bg-white/15 text-white' : 'bg-brand-700 text-white']">
      <svg viewBox="0 0 24 24" :class="glyph" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M3.5 10.5 12 3.5l8.5 7" />
        <path d="M5.5 9v10.5h13V9" />
        <path d="M12 18.5s-2.6-2.4-2.6-4.3a2.6 2.6 0 0 1 5.2 0c0 1.9-2.6 4.3-2.6 4.3Z" fill="currentColor" stroke="none" />
      </svg>
    </span>
    <span v-if="withName" class="font-display font-bold" :class="[text, light ? 'text-white' : 'text-sand-900']">{{ appName }}</span>
  </span>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { appName } from '@/lib/app'

const props = withDefaults(defineProps<{ size?: 'sm' | 'md' | 'lg'; withName?: boolean; light?: boolean }>(), {
  size: 'md',
  withName: true,
})
const box = computed(() => ({ sm: 'h-8 w-8', md: 'h-10 w-10', lg: 'h-16 w-16 rounded-2xl' })[props.size])
const glyph = computed(() => ({ sm: 'h-5 w-5', md: 'h-6 w-6', lg: 'h-9 w-9' })[props.size])
const text = computed(() => ({ sm: 'text-lead', md: 'text-h3', lg: 'text-h1' })[props.size])
</script>
