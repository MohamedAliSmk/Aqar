<template>
  <p v-if="message" class="notice notice-error animate-fade-up" role="alert">
    <CircleAlert class="mt-0.5 h-4 w-4 shrink-0" />
    <span class="whitespace-pre-line">{{ message }}</span>
  </p>
</template>

<script setup lang="ts">
import { CircleAlert } from 'lucide-vue-next'

defineProps<{ message?: string | null }>()
</script>
