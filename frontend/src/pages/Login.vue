<template>
  <main class="mx-auto flex min-h-screen max-w-md flex-col gap-6 p-6">
    <header class="flex flex-col gap-2">
      <RouterLink to="/" class="text-sm text-ink-gray-5">→ الرئيسية</RouterLink>
      <h1 class="text-2xl font-bold text-ink-gray-9">تسجيل الدخول</h1>
      <p class="text-base text-ink-gray-6">
        <template v-if="step === 'phone'">اكتب رقم موبايلك وهنبعتلك كود على واتساب.</template>
        <template v-else>
          بعتنا كود من {{ CODE_LENGTH }} أرقام على واتساب للرقم
          <bdi dir="ltr" class="font-medium text-ink-gray-8">{{ displayPhone }}</bdi>
        </template>
      </p>
    </header>

    <form v-if="step === 'phone'" class="flex flex-col gap-4" @submit.prevent="submitPhone">
      <FormControl
        v-model="phone"
        label="رقم الموبايل"
        type="tel"
        inputmode="tel"
        autocomplete="tel"
        placeholder="01xxxxxxxxx"
        dir="ltr"
        size="lg"
        :disabled="loading"
      />
      <ErrorMessage :message="error" />
      <Button variant="solid" size="lg" type="submit" :loading="loading" :disabled="!phone.trim()">
        ابعتلي الكود
      </Button>
      <p class="text-center text-xs text-ink-gray-5">
        لما تسجّل، إنت موافق على
        <RouterLink :to="{ name: 'Privacy' }" class="underline">سياسة الخصوصية</RouterLink>.
      </p>
    </form>

    <form v-else class="flex flex-col gap-4" @submit.prevent="submitCode">
      <FormControl
        ref="codeInput"
        v-model="code"
        label="الكود"
        type="text"
        inputmode="numeric"
        autocomplete="one-time-code"
        :maxlength="CODE_LENGTH"
        placeholder="------"
        dir="ltr"
        size="lg"
        class="tracking-[0.5em]"
        :disabled="loading"
      />
      <ErrorMessage :message="error" />
      <Button
        variant="solid"
        size="lg"
        type="submit"
        :loading="loading"
        :disabled="code.trim().length !== CODE_LENGTH"
      >
        دخول
      </Button>
      <div class="flex items-center justify-between text-sm">
        <button type="button" class="text-ink-gray-6 underline" @click="changePhone">
          غيّر الرقم
        </button>
        <button
          type="button"
          class="text-ink-gray-6 underline disabled:no-underline disabled:opacity-60"
          :disabled="resendIn > 0 || loading"
          @click="resend"
        >
          <template v-if="resendIn > 0">ابعت تاني بعد {{ resendIn }} ث</template>
          <template v-else>ابعت الكود تاني</template>
        </button>
      </div>
    </form>
  </main>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button, ErrorMessage, FormControl } from 'frappe-ui'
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
