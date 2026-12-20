<template>
  <!-- Bottom banner: "install the app" (second visit on, hidden 14 days after "not now"). -->
  <div
    v-if="showBanner"
    class="fixed inset-x-0 bottom-0 z-40 mx-auto max-w-md p-3"
    style="padding-bottom: max(0.75rem, env(safe-area-inset-bottom))"
  >
    <div class="flex items-center gap-3 rounded-xl border border-outline-gray-2 bg-white p-3 shadow-lg">
      <img :src="ICON" alt="" class="h-11 w-11 rounded-lg" />
      <div class="flex flex-1 flex-col">
        <p class="font-medium text-ink-gray-9">ثبّت {{ appName }} على موبايلك</p>
        <p class="text-sm text-ink-gray-6">يفتح أسرع، ومن غير المتصفح.</p>
      </div>
      <div class="flex flex-col gap-1">
        <Button variant="solid" @click="install">ثبّت</Button>
        <Button variant="ghost" size="sm" @click="dismissInstall">مش دلوقتي</Button>
      </div>
    </div>
  </div>

  <!-- iOS has no install dialog: show the steps. Also opened from the account page. -->
  <div
    v-if="pwaUi.iosStepsOpen"
    class="fixed inset-0 z-50 flex items-end justify-center bg-black/40"
    @click.self="pwaUi.iosStepsOpen = false"
  >
    <section
      class="flex w-full max-w-md flex-col gap-4 rounded-t-2xl bg-white p-6"
      style="padding-bottom: max(1.5rem, env(safe-area-inset-bottom))"
      role="dialog"
      aria-labelledby="ios-install-title"
    >
      <h2 id="ios-install-title" class="text-xl font-bold text-ink-gray-9">ثبّت {{ appName }} على الآيفون</h2>
      <ol class="flex flex-col gap-3 text-base text-ink-gray-8">
        <li class="flex items-center gap-3">
          <span class="flex h-7 w-7 items-center justify-center rounded-full bg-surface-gray-2 font-bold">١</span>
          <span>
            دوس على زرار المشاركة
            <svg class="inline h-5 w-5 align-text-bottom" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-label="مشاركة">
              <path d="M12 3v12M8 7l4-4 4 4M5 12v7a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7" />
            </svg>
            تحت في Safari
          </span>
        </li>
        <li class="flex items-center gap-3">
          <span class="flex h-7 w-7 items-center justify-center rounded-full bg-surface-gray-2 font-bold">٢</span>
          <span>اختار «إضافة إلى الشاشة الرئيسية» (<bdi dir="ltr">Add to Home Screen</bdi>)</span>
        </li>
        <li class="flex items-center gap-3">
          <span class="flex h-7 w-7 items-center justify-center rounded-full bg-surface-gray-2 font-bold">٣</span>
          <span>دوس «إضافة»، وهتلاقي الأيقونة على الشاشة</span>
        </li>
      </ol>
      <Button variant="solid" size="lg" @click="closeIosSteps">تمام</Button>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { Button } from 'frappe-ui'
import { appName } from '@/lib/app'
import { dismissInstall, pwa, pwaUi, startInstall } from '@/lib/pwa'

// A runtime URL (served by Frappe), not a module Vite should bundle.
const ICON = '/assets/aqar/frontend/icons/icon-192.png'
const route = useRoute()
// Never cover a form the user is in the middle of, or a payment.
const QUIET_ROUTES = new Set(['Login', 'NewListing', 'ReviewListing', 'TestCheckout', 'DawarlyNew'])

const showBanner = computed(
  () => pwa.bannerAllowed && !pwaUi.iosStepsOpen && !QUIET_ROUTES.has(String(route.name ?? '')),
)

function install() {
  startInstall()
}

function closeIosSteps() {
  pwaUi.iosStepsOpen = false
  dismissInstall()
}
</script>
