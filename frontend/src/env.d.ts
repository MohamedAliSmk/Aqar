/// <reference types="vite/client" />

declare module '*.vue' {
  import type { DefineComponent } from 'vue'
  const component: DefineComponent<object, object, unknown>
  export default component
}

// Set by the Jinja boot block in www/aqar.html (frappe-ui jinjaBootData).
interface Window {
  csrf_token?: string
  site_name?: string
  user?: string
}
