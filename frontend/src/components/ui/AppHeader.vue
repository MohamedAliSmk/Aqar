<template>
  <!-- Sticky page bar: back (on the right in RTL), title, and page actions. -->
  <header
    class="sticky top-0 z-30 transition-colors"
    :class="clear ? 'bg-transparent' : 'border-b border-sand-100 bg-sand-50/90 backdrop-blur-md'"
    style="padding-top: env(safe-area-inset-top)"
  >
    <div class="mx-auto flex h-14 w-full items-center gap-2 px-3" :class="wide ? 'max-w-5xl' : 'max-w-lg'">
      <button
        v-if="back !== false"
        type="button"
        class="btn btn-icon btn-ghost -ms-1 h-10 w-10 rounded-full"
        :class="clear ? 'bg-white/90 shadow-card hover:bg-white' : ''"
        aria-label="رجوع"
        @click="goBack"
      >
        <ArrowRight class="h-5 w-5" />
      </button>
      <h1 v-if="title" class="min-w-0 flex-1 truncate font-display text-lead font-semibold text-sand-900">{{ title }}</h1>
      <div v-else class="flex-1" />
      <slot name="actions" />
    </div>
  </header>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ArrowRight } from 'lucide-vue-next'
import { useRouter, type RouteLocationRaw } from 'vue-router'

const props = withDefaults(
  defineProps<{ title?: string; back?: RouteLocationRaw | false; transparent?: boolean; wide?: boolean }>(),
  { back: '/' },
)
const router = useRouter()

// A transparent bar (over a photo) turns solid once the page scrolls past it.
const scrolled = ref(false)
const clear = computed(() => props.transparent && !scrolled.value)
const onScroll = () => (scrolled.value = window.scrollY > 240)
onMounted(() => window.addEventListener('scroll', onScroll, { passive: true }))
onBeforeUnmount(() => window.removeEventListener('scroll', onScroll))

function goBack() {
  if (window.history.state?.back) router.back()
  else if (props.back !== false) router.push(props.back)
}
</script>
