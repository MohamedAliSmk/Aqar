/// <reference types="vite/client" />

declare module '*.vue' {
  import type { DefineComponent } from 'vue'
  const component: DefineComponent<object, object, unknown>
  export default component
}

// Set by the Jinja boot block in www/m.html (frappe-ui jinjaBootData).
interface Window {
  csrf_token?: string
  site_name?: string
  user?: string
  app_name?: string
  theme_color?: string
  sentry?: {
    dsn: string
    environment?: string
    release?: string | null
    traces_sample_rate?: number
  } | null
}
