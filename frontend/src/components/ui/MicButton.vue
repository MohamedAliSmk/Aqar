<template>
  <button
    type="button"
    class="relative flex shrink-0 items-center justify-center rounded-full transition"
    :class="[
      { sm: 'h-9 w-9', md: 'h-12 w-12', lg: 'h-20 w-20' }[size],
      recording ? 'animate-ring bg-accent-500 text-white' : tone === 'light' ? 'bg-brand-50 text-brand-700 hover:bg-brand-100' : 'bg-brand-700 text-white shadow-brand hover:bg-brand-800',
    ]"
    :aria-label="recording ? 'وقّف التسجيل' : label"
    :disabled="disabled"
  >
    <Square v-if="recording" :class="size === 'lg' ? 'h-7 w-7' : 'h-3.5 w-3.5'" fill="currentColor" />
    <Mic v-else :class="{ sm: 'h-[18px] w-[18px]', md: 'h-5 w-5', lg: 'h-9 w-9' }[size]" />
  </button>
</template>

<script setup lang="ts">
import { Mic, Square } from 'lucide-vue-next'

withDefaults(defineProps<{ recording: boolean; label?: string; size?: 'sm' | 'md' | 'lg'; tone?: 'solid' | 'light'; disabled?: boolean }>(), {
  label: 'سجّل بصوتك',
  size: 'md',
  tone: 'light',
})
</script>
