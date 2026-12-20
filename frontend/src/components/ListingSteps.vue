<template>
  <!-- Where the advertiser is in "اعرض شقتك": tell, photos, review & publish. -->
  <ol class="flex items-center gap-2" aria-label="الخطوات">
    <li v-for="(s, i) in STEPS" :key="s" class="flex flex-1 items-center gap-2">
      <span
        class="flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-cap font-bold"
        :class="i + 1 < current ? 'bg-brand-700 text-white' : i + 1 === current ? 'bg-brand-700 text-white ring-4 ring-brand-100' : 'bg-sand-100 text-sand-500'"
      >
        <Check v-if="i + 1 < current" class="h-4 w-4" />
        <template v-else>{{ ARABIC[i] }}</template>
      </span>
      <span class="truncate text-cap font-semibold" :class="i + 1 <= current ? 'text-sand-900' : 'text-sand-400'">{{ s }}</span>
      <span v-if="i < STEPS.length - 1" class="h-px flex-1 bg-sand-200" />
    </li>
  </ol>
</template>

<script setup lang="ts">
import { Check } from 'lucide-vue-next'

defineProps<{ current: 1 | 2 }>()
const STEPS = ['احكي وصوّر', 'راجع وانشر']
const ARABIC = ['١', '٢']
</script>
