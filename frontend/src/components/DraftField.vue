<template>
  <div class="field">
    <label :for="id" class="flex items-center gap-2 field-label">
      {{ LABELS[field] }}
      <span v-if="missing" class="chip chip-red">ناقص</span>
      <span v-else-if="unsure" class="chip chip-amber">اتأكد</span>
    </label>
    <select
      v-if="OPTIONS[field]"
      :id="id"
      :value="modelValue ?? ''"
      class="input"
      :class="stateClass"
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
      class="input"
      :class="[stateClass, numeric ? 'text-end' : '']"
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
const stateClass = computed(() => (props.missing ? 'input-missing' : props.unsure ? 'input-unsure' : ''))

function onInput(e: Event) {
  const raw = (e.target as HTMLInputElement).value
  if (!numeric.value) return emit('update:modelValue', raw || null)
  // Accept Arabic-Indic digits too.
  const ascii = raw.replace(/[٠-٩]/g, (d) => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d)))
  emit('update:modelValue', ascii === '' ? null : Number(ascii))
}
</script>
