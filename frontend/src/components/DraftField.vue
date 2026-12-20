<template>
  <div class="flex flex-col gap-1">
    <label :for="id" class="flex items-center gap-2 text-sm text-ink-gray-6">
      {{ LABELS[field] }}
      <span v-if="missing" class="rounded bg-surface-red-2 px-1.5 text-xs text-ink-red-4">ناقص</span>
      <span v-else-if="unsure" class="rounded bg-surface-amber-2 px-1.5 text-xs text-ink-gray-8">اتأكد</span>
    </label>
    <select
      v-if="OPTIONS[field]"
      :id="id"
      :value="modelValue ?? ''"
      class="h-10 rounded-lg border bg-surface-gray-1 px-3 text-base"
      :class="borderClass"
      @change="emit('update:modelValue', ($event.target as HTMLSelectElement).value || null)"
    >
      <option value="">اختار</option>
      <option v-for="o in OPTIONS[field]" :key="o.value" :value="o.value">{{ o.label }}</option>
    </select>
    <input
      v-else
      :id="id"
      :value="modelValue ?? ''"
      :type="numeric ? 'number' : 'text'"
      :inputmode="numeric ? 'numeric' : 'text'"
      :dir="numeric ? 'ltr' : 'rtl'"
      class="h-10 rounded-lg border bg-surface-gray-1 px-3 text-base"
      :class="borderClass"
      @input="onInput"
    />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { LABELS, OPTIONS } from '@/lib/listing'

const NUMERIC = new Set(['area_sqm', 'bedrooms', 'bathrooms', 'floor', 'price_egp', 'deposit_egp'])

const props = defineProps<{
  field: string
  modelValue: string | number | null
  missing?: boolean
  unsure?: boolean
  idPrefix?: string
}>()
const emit = defineEmits<{ 'update:modelValue': [string | number | null] }>()

const id = computed(() => `${props.idPrefix ?? 'f'}-${props.field}`)
const numeric = computed(() => NUMERIC.has(props.field))
const borderClass = computed(() =>
  props.missing ? 'border-outline-red-3 bg-surface-red-1' : props.unsure ? 'border-outline-amber-2' : 'border-outline-gray-2',
)

function onInput(e: Event) {
  const raw = (e.target as HTMLInputElement).value
  if (!numeric.value) return emit('update:modelValue', raw || null)
  // Accept Arabic-Indic digits too.
  const ascii = raw.replace(/[٠-٩]/g, (d) => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d)))
  emit('update:modelValue', ascii === '' ? null : Number(ascii))
}
</script>
