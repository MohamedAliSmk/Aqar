<template>
  <FrappeUIProvider>
    <AppNav />
    <RouterView />
    <InstallPrompt />
    <UpdateBanner />
  </FrappeUIProvider>
</template>

<script setup lang="ts">
import { FrappeUIProvider } from 'frappe-ui'
import AppNav from '@/components/AppNav.vue'
import InstallPrompt from '@/components/InstallPrompt.vue'
import UpdateBanner from '@/components/UpdateBanner.vue'
</script>
