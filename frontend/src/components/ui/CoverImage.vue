<template>
  <img v-if="src && !broken" :src="mediaUrl(src)" :alt="alt" :loading="eager ? 'eager' : 'lazy'" class="object-cover" @error="broken = true" />
  <div v-else class="flex items-center justify-center bg-gradient-to-br from-sand-100 to-sand-200 text-sand-400">
    <Building2 class="h-1/3 max-h-12 w-1/3 max-w-12" stroke-width="1.4" />
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { Building2 } from 'lucide-vue-next'
import { mediaUrl } from '@/lib/native'

defineProps<{ src: string | null | undefined; alt?: string; eager?: boolean }>()
const broken = ref(false)
</script>
