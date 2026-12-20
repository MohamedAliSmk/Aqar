<template>
  <div v-if="pwa.updateReady" class="fixed inset-x-0 top-0 z-50 mx-auto max-w-md p-3" style="padding-top: max(0.75rem, env(safe-area-inset-top))">
    <div class="flex items-center justify-between gap-3 rounded-xl bg-gray-900 p-3 text-white shadow-lg">
      <p class="text-sm">في نسخة جديدة من التطبيق.</p>
      <Button variant="solid" theme="gray" size="sm" @click="applyUpdate">حدّث</Button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Button } from 'frappe-ui'
import { applyUpdate, pwa } from '@/lib/pwa'
</script>
