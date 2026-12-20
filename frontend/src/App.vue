<template>
  <FrappeUIProvider>
    <RouterView />
    <InstallPrompt />
    <UpdateBanner />
  </FrappeUIProvider>
</template>

<script setup lang="ts">
import { FrappeUIProvider } from 'frappe-ui'
import InstallPrompt from '@/components/InstallPrompt.vue'
import UpdateBanner from '@/components/UpdateBanner.vue'
</script>
