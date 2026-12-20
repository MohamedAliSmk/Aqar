<template>
  <div v-if="pwa.updateReady" class="fixed inset-x-0 top-0 z-[1100] mx-auto max-w-md p-3 animate-fade-up" style="padding-top: max(0.75rem, env(safe-area-inset-top))">
    <div class="flex items-center justify-between gap-3 rounded-2xl bg-brand-900 p-3 ps-4 text-white shadow-float">
      <p class="flex items-center gap-2 text-small"><Sparkles class="h-4 w-4 text-accent-300" />في نسخة جديدة من التطبيق.</p>
      <button type="button" class="btn btn-sm bg-white text-brand-900 hover:bg-brand-50" @click="applyUpdate">حدّث</button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Sparkles } from 'lucide-vue-next'
import { applyUpdate, pwa } from '@/lib/pwa'
</script>
