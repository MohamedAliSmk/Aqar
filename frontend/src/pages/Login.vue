<template>
  <div class="flex min-h-screen flex-col">
    <AppHeader back="/" />
    <main class="mx-auto flex w-full max-w-sm flex-1 flex-col gap-8 px-5 pb-10 pt-4">
      <header class="flex flex-col items-center gap-4 text-center">
        <Logo size="lg" :with-name="false" />
        <div class="flex flex-col gap-2">
          <h1 class="font-display text-h1">{{ step === 'phone' ? 'أهلًا بيك' : 'اكتب الكود' }}</h1>
          <p class="text-body text-sand-600">
            <template v-if="step === 'phone'">اكتب رقم موبايلك وهنبعتلك كود على واتساب.</template>
            <template v-else>
              بعتنا كود من {{ CODE_LENGTH }} أرقام على واتساب للرقم
              <bdi dir="ltr" class="font-semibold text-sand-900">{{ displayPhone }}</bdi>
            </template>
          </p>
        </div>
      </header>

      <form v-if="step === 'phone'" class="flex flex-col gap-4" @submit.prevent="submitPhone">
        <div class="field">
          <label for="phone" class="field-label">رقم الموبايل</label>
          <div class="relative">
            <input
              id="phone"
              v-model="phone"
              class="input h-14 !pl-12 text-lead tracking-wider"
              type="tel"
              inputmode="tel"
              autocomplete="tel"
              placeholder="01xxxxxxxxx"
              dir="ltr"
              :disabled="loading"
            />
            <Smartphone class="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-sand-400" />
          </div>
        </div>
        <FormError :message="error" />
        <UiButton type="submit" size="lg" block :loading="loading" :disabled="!phone.trim()">
          <template #icon><MessageCircle class="h-5 w-5" /></template>
          ابعتلي الكود
        </UiButton>
        <p class="text-center text-cap text-sand-500">
          لما تسجّل، إنت موافق على
          <RouterLink :to="{ name: 'Privacy' }" class="link">سياسة الخصوصية</RouterLink>.
        </p>
      </form>

      <form v-else class="flex flex-col gap-4" @submit.prevent="submitCode">
        <label for="code" class="sr-only">الكود</label>
        <input
          id="code"
          v-model="code"
          class="input h-16 text-center font-display text-h1 tracking-[0.6em]"
          type="text"
          inputmode="numeric"
          autocomplete="one-time-code"
          :maxlength="CODE_LENGTH"
          placeholder="••••••"
          dir="ltr"
          :disabled="loading"
          autofocus
        />
        <FormError :message="error" />
        <UiButton type="submit" size="lg" block :loading="loading" :disabled="code.trim().length !== CODE_LENGTH">دخول</UiButton>
        <div class="flex items-center justify-between text-small">
          <button type="button" class="link" @click="changePhone">غيّر الرقم</button>
          <button type="button" class="font-medium text-brand-700 disabled:text-sand-400" :disabled="resendIn > 0 || loading" @click="resend">
            <template v-if="resendIn > 0">ابعت تاني بعد {{ resendIn }} ث</template>
            <template v-else>ابعت الكود تاني</template>
          </button>
        </div>
      </form>
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { MessageCircle, Smartphone } from 'lucide-vue-next'
import AppHeader from '@/components/ui/AppHeader.vue'
import FormError from '@/components/ui/FormError.vue'
import Logo from '@/components/ui/Logo.vue'
import UiButton from '@/components/ui/UiButton.vue'
import { ApiError } from '@/lib/api'
import { formatPhone } from '@/lib/phone'
import { sendOtp, verifyOtp } from '@/lib/session'

const CODE_LENGTH = 6
const RESEND_SECONDS = 60

const router = useRouter()
const route = useRoute()

const step = ref<'phone' | 'code'>('phone')
const phone = ref('')
const normalizedPhone = ref('')
const code = ref('')
const loading = ref(false)
const error = ref('')
const resendIn = ref(0)
let timer: number | undefined

const displayPhone = computed(() => formatPhone(normalizedPhone.value))

function startCountdown() {
  resendIn.value = RESEND_SECONDS
  window.clearInterval(timer)
  timer = window.setInterval(() => {
    resendIn.value -= 1
    if (resendIn.value <= 0) window.clearInterval(timer)
  }, 1000)
}
onBeforeUnmount(() => window.clearInterval(timer))

async function run(fn: () => Promise<void>) {
  loading.value = true
  error.value = ''
  try {
    await fn()
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'حصلت مشكلة. جرّب تاني.'
  } finally {
    loading.value = false
  }
}

function submitPhone() {
  return run(async () => {
    const res = await sendOtp(phone.value)
    normalizedPhone.value = res.phone
    code.value = ''
    step.value = 'code'
    startCountdown()
  })
}

function resend() {
  return run(async () => {
    await sendOtp(normalizedPhone.value)
    startCountdown()
  })
}

function changePhone() {
  step.value = 'phone'
  error.value = ''
  code.value = ''
}

function submitCode() {
  return run(async () => {
    const res = await verifyOtp(normalizedPhone.value, code.value.trim())
    const next = typeof route.query.next === 'string' ? route.query.next : null
    if (res.is_new || !res.user.full_name) {
      await router.replace({ name: 'Account', query: { welcome: '1', ...(next ? { next } : {}) } })
    } else {
      await router.replace(next ?? '/')
    }
  })
}

// Submit as soon as the full code is typed or pasted.
watch(code, (value) => {
  if (value.trim().length === CODE_LENGTH && !loading.value) submitCode()
})
</script>
