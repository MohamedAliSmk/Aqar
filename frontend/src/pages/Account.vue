<template>
  <main v-if="session.user" class="mx-auto flex min-h-screen max-w-md flex-col gap-6 p-6">
    <header class="flex flex-col gap-2">
      <RouterLink to="/" class="text-sm text-ink-gray-5">→ الرئيسية</RouterLink>
      <h1 class="text-2xl font-bold text-ink-gray-9">
        {{ welcome ? 'أهلًا بيك! كمّل بياناتك' : 'حسابي' }}
      </h1>
      <p class="text-base text-ink-gray-6">
        رقمك: <bdi dir="ltr" class="font-medium text-ink-gray-8">{{ formatPhone(session.user.phone) }}</bdi>
      </p>
    </header>

    <form class="flex flex-col gap-5" @submit.prevent="save">
      <FormControl v-model="fullName" label="اسمك" type="text" autocomplete="name" size="lg" />

      <fieldset class="flex flex-col gap-2">
        <legend class="mb-2 text-sm text-ink-gray-6">إنت مين؟</legend>
        <label
          v-for="option in roleOptions"
          :key="option.value"
          class="flex cursor-pointer items-start gap-3 rounded-lg border p-3"
          :class="role === option.value ? 'border-outline-gray-4 bg-surface-gray-2' : 'border-outline-gray-2'"
        >
          <input v-model="role" type="radio" name="role" :value="option.value" class="mt-1" />
          <span class="flex flex-col">
            <span class="font-medium text-ink-gray-8">{{ option.label }}</span>
            <span class="text-sm text-ink-gray-5">{{ option.hint }}</span>
          </span>
        </label>
      </fieldset>

      <ErrorMessage :message="error" />
      <p v-if="saved" class="text-sm text-ink-green-7">اتحفظ.</p>
      <Button variant="solid" size="lg" type="submit" :loading="saving" :disabled="!fullName.trim()">
        {{ welcome ? 'يلا بينا' : 'احفظ' }}
      </Button>
    </form>

    <section class="mt-auto flex flex-col gap-2 border-t border-outline-gray-2 pt-4">
      <p class="text-sm text-ink-gray-6">إعلاناتك النشطة: {{ session.user.active_listings_count }}</p>
      <Button v-if="pwa.installMode && !pwa.installed" variant="subtle" @click="startInstall">
        ثبّت التطبيق على موبايلك
      </Button>
      <Button variant="subtle" theme="red" :loading="loggingOut" @click="signOut">تسجيل خروج</Button>
    </section>
  </main>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button, ErrorMessage, FormControl } from 'frappe-ui'
import { ApiError } from '@/lib/api'
import { formatPhone } from '@/lib/phone'
import { pwa, startInstall } from '@/lib/pwa'
import { logout, session, updateProfile, type AppRole } from '@/lib/session'

const route = useRoute()
const router = useRouter()
const welcome = computed(() => route.query.welcome === '1')

const roleOptions: { value: AppRole; label: string; hint: string }[] = [
  { value: 'seeker', label: 'بدوّر على شقة', hint: 'عايز تأجر أو تشتري' },
  { value: 'owner', label: 'مالك', hint: 'عندك شقة عايز تعرضها' },
  { value: 'broker', label: 'سمسار', hint: 'بتعرض شقق لعملائك' },
]

const fullName = ref(session.user?.full_name ?? '')
const role = ref<AppRole>(session.user?.role ?? 'seeker')
const saving = ref(false)
const saved = ref(false)
const loggingOut = ref(false)
const error = ref('')

async function save() {
  saving.value = true
  saved.value = false
  error.value = ''
  try {
    await updateProfile({ full_name: fullName.value, role: role.value })
    if (welcome.value) {
      const next = typeof route.query.next === 'string' ? route.query.next : '/'
      await router.replace(next)
    } else {
      saved.value = true
    }
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'حصلت مشكلة. جرّب تاني.'
  } finally {
    saving.value = false
  }
}

async function signOut() {
  loggingOut.value = true
  try {
    await logout()
  } finally {
    loggingOut.value = false
    await router.replace('/')
  }
}
</script>
