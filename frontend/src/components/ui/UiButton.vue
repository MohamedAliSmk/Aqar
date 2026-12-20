<template>
  <component
    :is="to ? RouterLink : 'button'"
    :to="to"
    :type="to ? undefined : type"
    class="btn"
    :class="[VARIANTS[variant], SIZES[size], block ? 'w-full' : '']"
    :disabled="to ? undefined : disabled || loading"
    :aria-busy="loading || undefined"
  >
    <Spinner v-if="loading" class="h-5 w-5" />
    <slot v-else name="icon" />
    <slot />
  </component>
</template>

<script setup lang="ts">
import { RouterLink, type RouteLocationRaw } from 'vue-router'
import Spinner from './Spinner.vue'

// Full class names, so Tailwind's scanner keeps them.
const VARIANTS = {
  primary: 'btn-primary',
  accent: 'btn-accent',
  soft: 'btn-soft',
  outline: 'btn-outline',
  ghost: 'btn-ghost',
  danger: 'btn-danger',
  'danger-soft': 'btn-danger-soft',
  whatsapp: 'btn-whatsapp',
}
const SIZES = { sm: 'btn-sm', md: '', lg: 'btn-lg' }

withDefaults(
  defineProps<{
    variant?: keyof typeof VARIANTS
    size?: 'sm' | 'md' | 'lg'
    type?: 'button' | 'submit'
    loading?: boolean
    disabled?: boolean
    block?: boolean
    to?: RouteLocationRaw
  }>(),
  { variant: 'primary', size: 'md', type: 'button' },
)
</script>
