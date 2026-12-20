import { reactive } from 'vue'

// Install prompt + service worker updates for the PWA.
// Chrome/Android/desktop fire `beforeinstallprompt`; iOS Safari has no such event,
// so there we show the "Share → Add to Home Screen" steps instead.

export const DISMISS_KEY = 'aqar_install_dismissed_at'
export const DISMISS_DAYS = 14
// Don't greet a first-time visitor with an install banner: wait for a second visit.
export const VISITS_KEY = 'aqar_visits'
export const MIN_VISITS = 2

interface BeforeInstallPromptEvent extends Event {
  prompt(): Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>
}

export const pwa = reactive({
  /** 'native': we hold a beforeinstallprompt event; 'ios': show manual steps; null: can't install. */
  installMode: null as 'native' | 'ios' | null,
  installed: false,
  updateReady: false,
  bannerAllowed: false,
})

/** UI-only state shared by the banner and the account page. */
export const pwaUi = reactive({ iosStepsOpen: false })

/** Install from a button: the native dialog, or the iOS steps sheet. */
export function startInstall() {
  if (pwa.installMode === 'ios') pwaUi.iosStepsOpen = true
  else promptInstall()
}

let deferredPrompt: BeforeInstallPromptEvent | null = null
let waitingWorker: ServiceWorker | null = null

export function isIos(ua: string, maxTouchPoints = 0): boolean {
  if (/iPad|iPhone|iPod/.test(ua)) return true
  // iPadOS 13+ reports itself as a Mac; touch support gives it away.
  return /Macintosh/.test(ua) && maxTouchPoints > 1
}

/** Safari on iOS is the only iOS browser that can add a web app to the home screen... */
export function isIosSafari(ua: string, maxTouchPoints = 0): boolean {
  // ...except iOS 16.4+ also allows it from other browsers, but via different menus; keep Safari steps.
  return isIos(ua, maxTouchPoints) && /Safari/.test(ua) && !/CriOS|FxiOS|EdgiOS|OPiOS|GSA|FBAN|FBAV|Instagram/.test(ua)
}

export function isStandalone(win: Pick<Window, 'matchMedia'> & { navigator: { standalone?: boolean } }): boolean {
  return win.matchMedia?.('(display-mode: standalone)').matches || win.navigator.standalone === true
}

export function dismissedRecently(dismissedAt: string | null, now: number, days = DISMISS_DAYS): boolean {
  const at = Number(dismissedAt)
  if (!dismissedAt || !Number.isFinite(at)) return false
  return now - at < days * 24 * 3600 * 1000
}

export function shouldShowBanner(opts: {
  installMode: 'native' | 'ios' | null
  installed: boolean
  dismissedAt: string | null
  visits: number
  now: number
}): boolean {
  if (!opts.installMode || opts.installed) return false
  if (opts.visits < MIN_VISITS) return false
  return !dismissedRecently(opts.dismissedAt, opts.now)
}

function storage(): Storage | null {
  try {
    return window.localStorage
  } catch {
    return null
  }
}

function refreshBanner() {
  const s = storage()
  pwa.bannerAllowed = shouldShowBanner({
    installMode: pwa.installMode,
    installed: pwa.installed,
    dismissedAt: s?.getItem(DISMISS_KEY) ?? null,
    visits: Number(s?.getItem(VISITS_KEY) || 0),
    now: Date.now(),
  })
}

export function dismissInstall() {
  storage()?.setItem(DISMISS_KEY, String(Date.now()))
  refreshBanner()
}

/** Opens the browser's install dialog (native) — iOS callers show the steps instead. */
export async function promptInstall(): Promise<boolean> {
  if (!deferredPrompt) return false
  const event = deferredPrompt
  deferredPrompt = null
  await event.prompt()
  const { outcome } = await event.userChoice
  if (outcome === 'accepted') pwa.installed = true
  else pwa.installMode = null // Chrome won't fire the event again until the next load
  refreshBanner()
  return outcome === 'accepted'
}

export function applyUpdate() {
  if (!waitingWorker) return
  waitingWorker.postMessage({ type: 'SKIP_WAITING' })
}

function trackWaiting(reg: ServiceWorkerRegistration) {
  const mark = (worker: ServiceWorker | null) => {
    // A waiting worker with an active controller means "new version", not "first install".
    if (worker && navigator.serviceWorker.controller) {
      waitingWorker = worker
      pwa.updateReady = true
    }
  }
  mark(reg.waiting)
  reg.addEventListener('updatefound', () => {
    const worker = reg.installing
    worker?.addEventListener('statechange', () => {
      if (worker.state === 'installed') mark(worker)
    })
  })
}

async function registerServiceWorker() {
  if (!('serviceWorker' in navigator)) return
  try {
    const reg = await navigator.serviceWorker.register('/m/sw.js', { scope: '/m/' })
    trackWaiting(reg)
    let reloading = false
    navigator.serviceWorker.addEventListener('controllerchange', () => {
      // Only reload when the user asked for the update, not on the first install.
      if (reloading || !waitingWorker) return
      reloading = true
      window.location.reload()
    })
    // Long-lived sessions (an installed app left open) should still find updates.
    setInterval(() => reg.update().catch(() => {}), 60 * 60 * 1000)
  } catch (e) {
    console.warn('Service worker registration failed', e)
  }
}

export function setupPwa() {
  const s = storage()
  s?.setItem(VISITS_KEY, String(Number(s.getItem(VISITS_KEY) || 0) + 1))
  pwa.installed = isStandalone(window as unknown as Window & { navigator: { standalone?: boolean } })

  if (!pwa.installed && isIosSafari(navigator.userAgent, navigator.maxTouchPoints)) pwa.installMode = 'ios'

  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault() // keep Chrome's mini-infobar away; we show our own banner
    deferredPrompt = e as BeforeInstallPromptEvent
    pwa.installMode = 'native'
    refreshBanner()
  })
  window.addEventListener('appinstalled', () => {
    pwa.installed = true
    deferredPrompt = null
    refreshBanner()
  })
  refreshBanner()

  // The dev server has no built worker; registering there would cache dev files.
  if (import.meta.env.PROD) registerServiceWorker()
}
