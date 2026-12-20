// The PWA gets its boot data (app name, Sentry) from the Jinja block in
// www/m.html. The store apps' index.html is static, so the same values are
// baked in at build time (vite.config.ts). Imported first in main.ts, before
// anything reads window.app_name.
if (__NATIVE_BOOT__) {
  window.app_name = window.app_name || __NATIVE_BOOT__.app_name || undefined
  window.theme_color = window.theme_color || __NATIVE_BOOT__.theme_color || undefined
  window.sentry = window.sentry ?? __NATIVE_BOOT__.sentry
}

export {}
