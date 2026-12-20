<template>
  <form class="flex flex-col gap-2" role="search" @submit.prevent="submitText">
    <div
      class="flex items-center gap-2 rounded-2xl bg-white ring-1 transition focus-within:ring-2 focus-within:ring-brand-500"
      :class="[compact ? 'h-12 ps-3 pe-1.5 ring-sand-200' : 'h-16 ps-4 pe-2 shadow-float ring-sand-900/5', rec.recording.value ? 'ring-2 ring-accent-400' : '']"
    >
      <SearchIcon class="h-5 w-5 shrink-0 text-sand-400" />
      <input
        v-model="text"
        type="search"
        class="h-full min-w-0 flex-1 border-0 bg-transparent p-0 text-body text-sand-900 placeholder:text-sand-400 focus:ring-0"
        :class="compact ? '' : 'text-lead'"
        :placeholder="rec.recording.value ? 'بنسمعك...' : placeholder"
        :disabled="busy || rec.recording.value"
        enterkeyhint="search"
        aria-label="دوّر على شقة"
      />
      <span v-if="rec.recording.value" class="shrink-0 text-small font-semibold tabular-nums text-accent-600" dir="ltr">
        {{ formatSeconds(rec.seconds.value) }}
      </span>
      <Spinner v-if="busy && !rec.recording.value" class="h-5 w-5 shrink-0 text-brand-700" />
      <button
        v-if="text.trim() && !rec.recording.value && !busy"
        type="submit"
        class="btn btn-primary shrink-0 rounded-xl px-4"
        :class="compact ? 'h-9 text-small' : 'h-12'"
      >
        دوّر
      </button>
      <MicButton
        v-else-if="rec.supported"
        :recording="rec.recording.value"
        :label="'دوّر بصوتك'"
        :tone="compact ? 'light' : 'solid'"
        :size="compact ? 'sm' : 'md'"
        :disabled="busy"
        @click="toggleVoice"
      />
    </div>
    <p v-if="rec.recording.value" class="flex items-center gap-2 px-1 text-small" :class="light ? 'text-white/90' : 'text-sand-600'">
      <span class="h-2 w-2 animate-pulse rounded-full bg-accent-500" />
      قول اللي بتدور عليه ودوس تاني لما تخلص
    </p>
    <p v-else-if="busy" class="px-1 text-small" :class="light ? 'text-white/90' : 'text-sand-600'">بنفهم طلبك...</p>
    <FormError :message="error || rec.error.value" />
  </form>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Search as SearchIcon } from 'lucide-vue-next'
import FormError from '@/components/ui/FormError.vue'
import MicButton from '@/components/ui/MicButton.vue'
import Spinner from '@/components/ui/Spinner.vue'
import { formatSeconds, useRecorder } from '@/lib/recorder'
import { filtersToQuery, parseQuery } from '@/lib/search'
import { session } from '@/lib/session'

withDefaults(defineProps<{ compact?: boolean; light?: boolean; placeholder?: string }>(), {
  placeholder: 'عايز شقة 3 أوض في التجمع تحت 15 ألف',
})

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
