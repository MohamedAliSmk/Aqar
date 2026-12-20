<template>
  <div class="min-h-screen">
    <AppHeader title="إعلاناتي" back="/account">
      <template #actions>
        <UiButton size="sm" to="/sell"><Plus class="h-4 w-4" />إعلان جديد</UiButton>
      </template>
    </AppHeader>
    <main class="page flex flex-col gap-4 pt-4">
      <p v-if="route.query.published" class="notice notice-success animate-fade-up">
        <PartyPopper class="mt-0.5 h-5 w-5 shrink-0" />
        <span><b>إعلانك اتنشر!</b> هيفضل ظاهر 30 يوم.</span>
      </p>
      <p v-if="route.query.review" class="notice notice-warn animate-fade-up">
        <Hourglass class="mt-0.5 h-5 w-5 shrink-0" />
        <span>إعلانك وصلنا. شكله شبه شقة منشورة قبل كده، ففريقنا هيراجعه الأول وبعدين يظهر.</span>
      </p>

      <template v-if="loading"><Skeleton v-for="i in 3" :key="i" class="h-36" /></template>
      <FormError :message="error" />
      <EmptyState v-if="!loading && !error && !rows.length" :icon="Megaphone" title="لسه معندكش إعلانات" text="اعرض شقتك في أقل من دقيقة بصوتك أو بالكتابة.">
        <UiButton to="/sell">اعرض شقتك</UiButton>
      </EmptyState>

      <ul class="flex flex-col gap-3">
        <li v-for="r in rows" :key="r.name" class="card flex flex-col gap-3 p-3">
          <div class="flex gap-3">
            <CoverImage :src="r.cover" class="h-24 w-24 shrink-0 rounded-xl" />
            <div class="flex min-w-0 flex-1 flex-col gap-1">
              <div class="flex items-start justify-between gap-2">
                <p class="truncate font-semibold text-sand-900">{{ r.title || 'مسودة' }}</p>
                <span class="chip shrink-0" :class="STATUS[r.status].cls">{{ STATUS[r.status].label }}</span>
              </div>
              <p v-if="r.price_egp" class="font-display font-bold text-sand-900">
                {{ formatPrice(r.price_egp) }} ج.م<span v-if="r.payment === 'monthly'" class="text-small font-normal text-sand-500"> / شهر</span>
              </p>
              <p v-if="r.district" class="flex items-center gap-1 text-cap text-sand-500"><MapPin class="h-3.5 w-3.5" />{{ r.district }}</p>
              <p v-if="r.status === 'active' && r.expires_on" class="flex items-center gap-1 text-cap text-sand-500">
                <CalendarClock class="h-3.5 w-3.5" />ظاهر لحد {{ r.expires_on }}
              </p>
            </div>
          </div>
          <div class="flex flex-wrap gap-2 border-t border-sand-100 pt-3">
            <UiButton v-if="r.status === 'draft'" size="sm" variant="soft" :to="{ name: 'ReviewListing', params: { listing: r.name } }">
              <PenLine class="h-4 w-4" />كمّل الإعلان
            </UiButton>
            <UiButton v-if="r.status === 'active' && r.unit" size="sm" variant="outline" :to="{ name: 'Unit', params: { name: r.unit } }">
              <Eye class="h-4 w-4" />شوفه
            </UiButton>
            <UiButton
              v-for="a in actionsFor(r)"
              :key="a.action"
              size="sm"
              :variant="a.action === 'renew' ? 'primary' : a.action === 'stop' ? 'ghost' : 'outline'"
              :loading="busy === r.name + a.action"
              @click="act(r, a.action)"
            >
              {{ a.label }}
            </UiButton>
          </div>
          <FormError v-if="rowError[r.name]" :message="rowError[r.name]" />
        </li>
      </ul>
    </main>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { CalendarClock, Eye, Hourglass, MapPin, Megaphone, PartyPopper, PenLine, Plus } from 'lucide-vue-next'
import AppHeader from '@/components/ui/AppHeader.vue'
import CoverImage from '@/components/ui/CoverImage.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import FormError from '@/components/ui/FormError.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import UiButton from '@/components/ui/UiButton.vue'
import { ApiError } from '@/lib/api'
import { myListings, type MyListing } from '@/lib/listing'
import { updateListingStatus } from '@/lib/search'

const route = useRoute()
const rows = ref<MyListing[]>([])
const loading = ref(true)
const error = ref('')

const STATUS: Record<MyListing['status'], { label: string; cls: string }> = {
  draft: { label: 'مسودة', cls: 'chip-neutral' },
  review: { label: 'قيد المراجعة', cls: 'chip-amber' },
  active: { label: 'منشور', cls: 'chip-brand' },
  expired: { label: 'منتهي', cls: 'chip-neutral' },
  removed: { label: 'متشال', cls: 'chip-red' },
}

const formatPrice = (n: number) => new Intl.NumberFormat('ar-EG').format(n)

type Action = 'renew' | 'stop' | 'rented'
const busy = ref('')
const rowError = reactive<Record<string, string>>({})

function actionsFor(r: MyListing): { action: Action; label: string }[] {
  if (r.status === 'active')
    return [
      { action: 'renew', label: 'جدّد 30 يوم' },
      { action: 'rented', label: r.purpose === 'rent' ? 'اتأجرت' : 'اتباعت' },
      { action: 'stop', label: 'وقّف الإعلان' },
    ]
  if (r.status === 'review') return [{ action: 'stop', label: 'وقّف الإعلان' }]
  if (r.status === 'expired' || r.status === 'removed') return [{ action: 'renew', label: 'انشره تاني' }]
  return []
}

async function act(r: MyListing, action: Action) {
  if (action === 'rented' && !window.confirm('متأكد؟ الإعلان هيتقفل ومش هيظهر في البحث تاني.')) return
  busy.value = r.name + action
  delete rowError[r.name]
  try {
    await updateListingStatus(r.name, action)
    rows.value = await myListings()
  } catch (e) {
    rowError[r.name] = e instanceof ApiError ? e.message : 'حصلت مشكلة.'
  } finally {
    busy.value = ''
  }
}

onMounted(async () => {
  try {
    rows.value = await myListings()
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'حصلت مشكلة.'
  } finally {
    loading.value = false
  }
})
</script>
