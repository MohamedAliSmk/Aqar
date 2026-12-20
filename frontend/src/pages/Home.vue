<template>
  <main class="mx-auto flex min-h-screen max-w-md flex-col gap-6 p-6">
    <header class="flex flex-col gap-2">
      <h1 class="text-3xl font-bold text-ink-gray-9">عقار</h1>
      <p class="text-base text-ink-gray-6">
        اعرض شقتك في أقل من دقيقة بالفويس أو الكتابة، وكل شقة بتظهر مرة واحدة بس.
      </p>
    </header>

    <div class="flex flex-col gap-3">
      <Button variant="solid" size="lg">اعرض شقتك</Button>
      <Button variant="subtle" size="lg">دوّر على شقة</Button>
    </div>

    <section class="rounded-lg border border-outline-gray-2 p-4 text-sm">
      <p class="font-medium text-ink-gray-8">حالة السيرفر</p>
      <p v-if="ping.loading" class="text-ink-gray-5">بنتأكد...</p>
      <p v-else-if="ping.error" class="text-ink-red-4">
        السيرفر مش بيرد. اتأكد إن bench شغال.
      </p>
      <p v-else-if="ping.data" class="text-ink-green-7">
        شغال (aqar {{ ping.data.version }}، المستخدم: {{ ping.data.user }})
      </p>
    </section>
  </main>
</template>

<script setup lang="ts">
import { Button, useCall } from 'frappe-ui'

interface PingResponse {
  ok: boolean
  app: string
  version: string
  user: string
}

const ping = useCall<PingResponse>({
  url: '/api/v2/method/aqar.api.system.ping',
})
</script>
