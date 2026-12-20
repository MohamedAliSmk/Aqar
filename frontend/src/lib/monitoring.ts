import type { App } from 'vue'
import type { Router } from 'vue-router'

// Browser error reporting. Sentry loads only when the server sends a DSN in the
// boot data (www/m.py), so dev and sites without Sentry download nothing extra.
export async function initMonitoring(app: App, router: Router) {
  const cfg = window.sentry
  if (!cfg?.dsn) return
  const Sentry = await import('@sentry/vue')
  Sentry.init({
    app,
    dsn: cfg.dsn,
    environment: cfg.environment,
    release: cfg.release || undefined,
    integrations: cfg.traces_sample_rate ? [Sentry.browserTracingIntegration({ router })] : [],
    tracesSampleRate: cfg.traces_sample_rate || 0,
  })
  // Only the Frappe user id: phone numbers are personal data (Egypt's PDPL).
  if (window.user && window.user !== 'Guest') Sentry.setUser({ id: window.user })
}
