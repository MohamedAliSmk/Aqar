<template>
  <main class="mx-auto flex min-h-screen max-w-md flex-col gap-6 p-6">
    <nav class="flex items-center justify-between text-sm">
      <RouterLink v-if="session.user" to="/favorites" class="text-ink-gray-7 underline">المفضلة</RouterLink>
      <span v-else />
      <RouterLink v-if="session.user" to="/account" class="text-ink-gray-7 underline">
        {{ session.user.full_name || 'حسابي' }}
      </RouterLink>
      <RouterLink v-else to="/login" class="text-ink-gray-7 underline">تسجيل الدخول</RouterLink>
    </nav>

    <header class="flex flex-col gap-2">
      <h1 class="text-3xl font-bold text-ink-gray-9">{{ appName }}</h1>
      <p class="text-base text-ink-gray-6">قول أو اكتب إنت عايز إيه، وكل شقة هتظهرلك مرة واحدة بس.</p>
    </header>

    <SearchBox />

    <div class="grid grid-cols-2 gap-2">
      <Button variant="subtle" size="lg" @click="router.push({ name: 'Search', query: { purpose: 'rent' } })">
        شقق للإيجار
      </Button>
      <Button variant="subtle" size="lg" @click="router.push({ name: 'Search', query: { purpose: 'sale' } })">
        شقق للبيع
      </Button>
    </div>

    <section class="flex flex-col gap-3 rounded-lg border border-outline-gray-2 p-4">
      <p class="font-medium text-ink-gray-8">مش لاقي اللي بتدور عليه؟</p>
      <p class="text-sm text-ink-gray-6">قولنا عايز إيه، وفريقنا يدوّرلك ويبعتلك ترشيحات.</p>
      <Button variant="subtle" size="lg" @click="router.push({ name: 'DawarlyNew' })">دوّرلي</Button>
      <Button v-if="session.user" variant="ghost" @click="router.push({ name: 'MyRequests' })">طلباتي</Button>
    </section>

    <section class="flex flex-col gap-3 rounded-lg border border-outline-gray-2 p-4">
      <p class="font-medium text-ink-gray-8">عندك شقة؟</p>
      <p class="text-sm text-ink-gray-6">اعرضها في أقل من دقيقة بالفويس أو الكتابة.</p>
      <Button variant="solid" size="lg" @click="router.push('/sell')">اعرض شقتك</Button>
      <Button v-if="session.user" variant="ghost" @click="router.push('/my-listings')">إعلاناتي</Button>
    </section>
  </main>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import { Button } from 'frappe-ui'
import SearchBox from '@/components/SearchBox.vue'
import { session } from '@/lib/session'
import { appName } from '@/lib/app'

const router = useRouter()
</script>
