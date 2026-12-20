<template>
  <form class="flex flex-col gap-2" @submit.prevent="submitText">
    <div class="flex items-center gap-2 rounded-xl border border-outline-gray-3 bg-surface-white p-2 shadow-sm">
      <input
        v-model="text"
        type="search"
        class="min-w-0 flex-1 border-0 bg-transparent text-base focus:ring-0"
        placeholder="عايز شقة 3 أوض في التجمع تحت 15 ألف"
        :disabled="busy || rec.recording.value"
        enterkeyhint="search"
      />
      <button
        v-if="rec.supported"
        type="button"
        class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full"
        :class="rec.recording.value ? 'animate-pulse bg-surface-red-5 text-ink-white' : 'bg-surface-gray-2 text-ink-gray-8'"
        :aria-label="rec.recording.value ? 'وقّف التسجيل' : 'دوّر بصوتك'"
        :disabled="busy"
        @click="toggleVoice"
      >
        <svg v-if="!rec.recording.value" viewBox="0 0 24 24" class="h-5 w-5" fill="currentColor" aria-hidden="true">
          <path d="M12 14a3 3 0 0 0 3-3V5a3 3 0 1 0-6 0v6a3 3 0 0 0 3 3Zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.92V21h2v-3.08A7 7 0 0 0 19 11h-2Z" />
        </svg>
        <span v-else class="h-3 w-3 rounded-sm bg-surface-white" />
      </button>
      <Button type="submit" variant="solid" :loading="busy && !rec.recording.value" :disabled="!text.trim() || rec.recording.value">
        دوّر
      </Button>
    </div>
    <p v-if="rec.recording.value" class="text-sm text-ink-gray-6">
      بنسمعك... قول اللي بتدور عليه ودوس تاني لما تخلص ({{ formatSeconds(rec.seconds.value) }})
    </p>
    <p v-else-if="busy" class="text-sm text-ink-gray-6">بنفهم طلبك...</p>
    <ErrorMessage :message="error || rec.error.value" />
  </form>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Button, ErrorMessage } from 'frappe-ui'
import { formatSeconds, useRecorder } from '@/lib/recorder'
import { filtersToQuery, parseQuery } from '@/lib/search'
import { session } from '@/lib/session'

const router = useRouter()
const rec = useRecorder()
const text = ref('')
const busy = ref(false)
const error = ref('')

// Voice search is capped well under the listing recorder's 2 minutes.
const MAX_VOICE_SECONDS = 20

async function run(input: { text?: string; audio?: Blob }) {
  busy.value = true
  error.value = ''
  try {
    const filters = await parseQuery(input)
    await router.push({ name: 'Search', query: { ...filtersToQuery(filters, input.text) } })
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'حصلت مشكلة. جرّب تاني.'
  } finally {
    busy.value = false
  }
}

function submitText() {
  if (text.value.trim()) run({ text: text.value.trim() })
}

function toggleVoice() {
  if (rec.recording.value) return rec.stop()
  if (!session.user) {
    // Only signed-in users can upload a voice note.
    router.push({ name: 'Login', query: { next: '/' } })
    return
  }
  rec.start()
}

watch(rec.seconds, (s) => s >= MAX_VOICE_SECONDS && rec.stop())
watch(rec.blob, (blob) => blob && run({ audio: blob, text: text.value.trim() || undefined }))
</script>
