<template>
  <Teleport to="body">
    <Transition
      enter-from-class="opacity-0"
      leave-to-class="opacity-0"
      enter-active-class="transition duration-200"
      leave-active-class="transition duration-150"
    >
      <div v-if="open" class="fixed inset-0 z-[1100] flex items-end justify-center bg-sand-900/40 md:items-center" @click.self="emit('close')">
        <section
          class="flex max-h-[90vh] w-full max-w-lg flex-col rounded-t-3xl bg-white shadow-float md:rounded-3xl"
          style="padding-bottom: env(safe-area-inset-bottom)"
          role="dialog"
          :aria-label="title"
        >
          <div class="mx-auto mt-2.5 h-1.5 w-10 rounded-full bg-sand-200 md:hidden" />
          <header class="flex items-center justify-between px-5 pb-2 pt-3">
            <h2 class="font-display text-h3">{{ title }}</h2>
            <button type="button" class="btn btn-icon btn-ghost h-9 w-9 rounded-full" aria-label="اقفل" @click="emit('close')">
              <X class="h-5 w-5" />
            </button>
          </header>
          <div class="overflow-y-auto px-5 pb-4"><slot /></div>
          <footer v-if="$slots.footer" class="border-t border-sand-100 px-5 py-3"><slot name="footer" /></footer>
        </section>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { X } from 'lucide-vue-next'

defineProps<{ open: boolean; title: string }>()
const emit = defineEmits<{ close: [] }>()
</script>
