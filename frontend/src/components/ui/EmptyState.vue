<template>
  <section class="flex flex-col items-center gap-3 px-6 py-10 text-center">
    <div class="flex h-16 w-16 items-center justify-center rounded-2xl" :class="tone === 'accent' ? 'bg-accent-50 text-accent-600' : 'bg-brand-50 text-brand-700'">
      <component :is="icon" class="h-8 w-8" stroke-width="1.6" />
    </div>
    <p class="font-display text-h3 text-sand-900">{{ title }}</p>
    <p v-if="text" class="max-w-xs text-small text-sand-600">{{ text }}</p>
    <div v-if="$slots.default" class="mt-2 flex w-full max-w-xs flex-col gap-2"><slot /></div>
  </section>
</template>

<script setup lang="ts">
import type { Component } from 'vue'

defineProps<{ icon: Component; title: string; text?: string; tone?: 'brand' | 'accent' }>()
</script>
