<template>
  <main v-if="session.user" class="page flex flex-col gap-5 pt-0">
    <!-- Profile header -->
    <header class="-mx-4 flex flex-col items-center gap-3 bg-gradient-to-b from-brand-50 to-sand-50 px-4 pb-4 pt-8 text-center" style="padding-top: max(2rem, env(safe-area-inset-top))">
      <span class="flex h-20 w-20 items-center justify-center rounded-full bg-brand-700 font-display text-h1 text-white shadow-brand">
        {{ (session.user.full_name || '؟').slice(0, 1) }}
      </span>
      <div class="flex flex-col gap-1">
        <h1 class="font-display text-h2">{{ welcome ? 'أهلًا بيك! كمّل بياناتك' : session.user.full_name || 'حسابي' }}</h1>
        <p class="text-small text-sand-600">
          <bdi dir="ltr" class="font-medium">{{ formatPhone(session.user.phone) }}</bdi>
          <span v-if="session.user.verified" class="chip chip-brand ms-1 align-middle"><BadgeCheck class="h-3.5 w-3.5" />موثّق</span>
        </p>
      </div>
    </header>

    <!-- Shortcuts (not on the first-run welcome form) -->
    <nav v-if="!welcome" class="card divide-y divide-sand-100 overflow-hidden">
      <RouterLink v-for="l in links" :key="l.label" :to="l.to" class="flex items-center gap-3 px-4 py-3.5 transition hover:bg-sand-25">
        <span class="flex h-10 w-10 items-center justify-center rounded-xl" :class="l.cls"><component :is="l.icon" class="h-5 w-5" /></span>
        <span class="flex flex-1 flex-col">
          <span class="font-semibold text-sand-900">{{ l.label }}</span>
          <span v-if="l.hint" class="text-cap text-sand-500">{{ l.hint }}</span>
        </span>
        <ChevronLeft class="h-5 w-5 text-sand-300" />
      </RouterLink>
      <button v-if="pwa.installMode && !pwa.installed" type="button" class="flex w-full items-center gap-3 px-4 py-3.5 text-start transition hover:bg-sand-25" @click="startInstall">
        <span class="flex h-10 w-10 items-center justify-center rounded-xl bg-sand-100 text-sand-700"><Download class="h-5 w-5" /></span>
        <span class="flex-1 font-semibold text-sand-900">ثبّت التطبيق على موبايلك</span>
        <ChevronLeft class="h-5 w-5 text-sand-300" />
      </button>
    </nav>

    <form class="card card-pad flex flex-col gap-5" @submit.prevent="save">
      <h2 v-if="!welcome" class="section-title">بياناتك</h2>
      <div class="field">
        <label for="name" class="field-label">اسمك</label>
        <input id="name" v-model="fullName" class="input" type="text" autocomplete="name" placeholder="الاسم اللي هيظهر للناس" />
      </div>

      <fieldset class="flex flex-col gap-2">
        <legend class="field-label mb-2">إنت مين؟</legend>
        <label
          v-for="option in roleOptions"
          :key="option.value"
          class="flex cursor-pointer items-center gap-3 rounded-xl p-3 ring-1 transition"
          :class="role === option.value ? 'bg-brand-50/60 ring-2 ring-brand-600' : 'ring-sand-200 hover:ring-sand-300'"
        >
          <input v-model="role" type="radio" name="role" :value="option.value" class="sr-only" />
          <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl" :class="role === option.value ? 'bg-brand-700 text-white' : 'bg-sand-100 text-sand-600'">
            <component :is="option.icon" class="h-5 w-5" />
          </span>
          <span class="flex flex-1 flex-col">
            <span class="font-semibold text-sand-900">{{ option.label }}</span>
            <span class="text-cap text-sand-500">{{ option.hint }}</span>
          </span>
          <CircleCheck v-if="role === option.value" class="h-5 w-5 text-brand-700" />
        </label>
      </fieldset>

      <FormError :message="error" />
      <p v-if="saved" class="notice notice-success"><Check class="h-4 w-4" />اتحفظ.</p>
      <UiButton type="submit" size="lg" block :loading="saving" :disabled="!fullName.trim()">
        {{ welcome ? 'يلا بينا' : 'احفظ' }}
      </UiButton>
    </form>

    <template v-if="!welcome">
      <UiButton variant="outline" block :loading="loggingOut" @click="signOut">
        <template #icon><LogOut class="h-5 w-5" /></template>
        تسجيل خروج
      </UiButton>

      <section class="flex flex-col gap-3 rounded-2xl p-4 ring-1" :class="confirmDelete ? 'bg-red-50/60 ring-red-200' : 'ring-sand-100'">
        <button v-if="!confirmDelete" type="button" class="flex items-center gap-2 text-start text-small font-medium text-red-700" @click="confirmDelete = true">
          <Trash2 class="h-4 w-4" />امسح حسابي
        </button>
        <template v-else>
          <p class="font-semibold text-sand-900">متأكد إنك عايز تمسح حسابك؟</p>
          <p class="text-small text-sand-600">
            إعلاناتك هتتشال، والمفضلة هتتمسح، واسمك ورقمك هيتشالوا من عندنا. الحاجات اللي القانون بيطلب نحتفظ بيها
            (زي المدفوعات) بتفضل من غير اسمك ولا رقمك. مينفعش نرجّع الحساب بعد كده.
          </p>
          <FormError :message="deleteError" />
          <div class="flex gap-2">
            <UiButton variant="danger" :loading="deleting" @click="removeAccount">أيوه، امسح حسابي</UiButton>
            <UiButton variant="ghost" @click="confirmDelete = false">لأ</UiButton>
          </div>
        </template>
      </section>
      <RouterLink :to="{ name: 'Privacy' }" class="text-center text-cap text-sand-500 hover:underline">سياسة الخصوصية</RouterLink>
    </template>
  </main>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  BadgeCheck,
  Briefcase,
  Check,
  ChevronLeft,
  CircleCheck,
  Download,
  Heart,
  KeyRound,
  LayoutList,
  LogOut,
  Radar,
  Search,
  Trash2,
} from 'lucide-vue-next'
import FormError from '@/components/ui/FormError.vue'
import UiButton from '@/components/ui/UiButton.vue'
import { formatNumber } from '@/lib/search'
import { ApiError } from '@/lib/api'
import { formatPhone } from '@/lib/phone'
import { pwa, startInstall } from '@/lib/pwa'
import { deleteAccount, logout, session, updateProfile, type AppRole } from '@/lib/session'

const route = useRoute()
const router = useRouter()
const welcome = computed(() => route.query.welcome === '1')

const roleOptions = [
  { value: 'seeker', label: 'بدوّر على شقة', hint: 'عايز تأجر أو تشتري', icon: Search },
  { value: 'owner', label: 'مالك', hint: 'عندك شقة عايز تعرضها', icon: KeyRound },
  { value: 'broker', label: 'سمسار', hint: 'بتعرض شقق لعملائك', icon: Briefcase },
] satisfies { value: AppRole; label: string; hint: string; icon: unknown }[]

const links = computed(() => [
  {
    label: 'إعلاناتي',
    hint: `${formatNumber(session.user?.active_listings_count ?? 0)} إعلان نشط`,
    to: '/my-listings',
    icon: LayoutList,
    cls: 'bg-brand-50 text-brand-700',
  },
  { label: 'طلبات دوّرلي', hint: 'ترشيحات فريقنا ليك', to: '/requests', icon: Radar, cls: 'bg-accent-50 text-accent-600' },
  { label: 'المفضلة', hint: 'الشقق اللي حفظتها', to: '/favorites', icon: Heart, cls: 'bg-red-50 text-red-600' },
])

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

const confirmDelete = ref(false)
const deleting = ref(false)
const deleteError = ref('')

async function removeAccount() {
  deleting.value = true
  deleteError.value = ''
  try {
    await deleteAccount()
    await router.replace('/')
  } catch (e) {
    deleteError.value = e instanceof ApiError ? e.message : 'حصلت مشكلة. جرّب تاني.'
  } finally {
    deleting.value = false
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
