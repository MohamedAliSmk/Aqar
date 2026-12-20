// Store apps (Capacitor) vs the PWA. Every native feature here has a web
// fallback, so the same pages work in the browser and inside the apps.
//
// Two different questions:
//  - isNativeBuild: was this bundle built with `--mode native`? Decides the API
//    origin and router base (the bundle is served from the app, not from Frappe).
//  - isNativeApp(): are we running inside Capacitor right now? Decides which
//    plugin or browser API to call.
import { Capacitor } from '@capacitor/core'

export const isNativeBuild: boolean = __NATIVE__

export function isNativeApp(): boolean {
  return Capacitor.isNativePlatform()
}

export function platform(): 'android' | 'ios' | 'web' {
  return Capacitor.getPlatform() as 'android' | 'ios' | 'web'
}

/**
 * URL for a backend path such as /api/method/x or /files/a.jpg.
 * The PWA is served by Frappe, so relative paths already work; the store apps
 * load their files from the device and must call the server by its full URL.
 * Absolute URLs (R2 photos, Paymob) are returned unchanged.
 */
export function apiUrl(path: string, base: string = __API_URL__): string {
  if (!base || !path.startsWith('/') || path.startsWith('//')) return path
  return base + path
}

/** Same as apiUrl, but tolerates empty values (a unit with no cover photo). */
export function mediaUrl<T extends string | null | undefined>(url: T): T {
  return (url ? apiUrl(url) : url) as T
}

// ---------------------------------------------------------------- location

export interface LatLng {
  lat: number
  lng: number
}

/**
 * The device position, or null if the user said no or it timed out.
 * Native: the Geolocation plugin, which asks for the OS permission first.
 * Web: navigator.geolocation.
 */
export async function currentPosition(
  opts: { highAccuracy?: boolean; timeout?: number } = {},
): Promise<LatLng | null> {
  const timeout = opts.timeout ?? 10000
  if (isNativeApp()) {
    const { Geolocation } = await import('@capacitor/geolocation')
    try {
      let perm = await Geolocation.checkPermissions()
      if (perm.location !== 'granted' && perm.coarseLocation !== 'granted') {
        perm = await Geolocation.requestPermissions()
      }
      if (perm.location !== 'granted' && perm.coarseLocation !== 'granted') return null
      const pos = await Geolocation.getCurrentPosition({ enableHighAccuracy: !!opts.highAccuracy, timeout })
      return { lat: pos.coords.latitude, lng: pos.coords.longitude }
    } catch {
      return null
    }
  }
  if (typeof navigator === 'undefined' || !navigator.geolocation) return null
  return new Promise((resolve) =>
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ lat: p.coords.latitude, lng: p.coords.longitude }),
      () => resolve(null),
      { enableHighAccuracy: !!opts.highAccuracy, timeout },
    ),
  )
}

// ---------------------------------------------------------------- photos

/** Read a file the Camera plugin left on the device into a File we can upload. */
async function fileFromWebPath(webPath: string, format: string | undefined, i: number): Promise<File> {
  const blob = await (await fetch(webPath)).blob()
  const ext = (format || 'jpeg').toLowerCase()
  const type = blob.type || `image/${ext === 'jpg' ? 'jpeg' : ext}`
  return new File([blob], `photo-${Date.now()}-${i}.${ext}`, { type })
}

/**
 * Native camera or gallery (store apps only; the PWA keeps its <input type=file>).
 * Returns [] when the user cancels.
 */
export async function pickPhotos(source: 'camera' | 'gallery', limit: number): Promise<File[]> {
  const { Camera, MediaTypeSelection } = await import('@capacitor/camera')
  try {
    if (source === 'camera') {
      const r = await Camera.takePhoto({ quality: 85, correctOrientation: true })
      return r.webPath ? [await fileFromWebPath(r.webPath, r.metadata?.format, 0)] : []
    }
    const { results } = await Camera.chooseFromGallery({
      mediaType: MediaTypeSelection.Photo,
      allowMultipleSelection: true,
      limit,
      quality: 85,
      includeMetadata: true,
    })
    const files = await Promise.all(
      results.slice(0, limit).filter((r) => r.webPath).map((r, i) => fileFromWebPath(r.webPath!, r.metadata?.format, i)),
    )
    return files
  } catch (e) {
    // Cancelling the picker rejects; that's not an error for us.
    if (/cancel/i.test(String((e as Error)?.message ?? e))) return []
    throw e
  }
}

// ---------------------------------------------------------------- links

/**
 * Open an outside page (Paymob checkout). The PWA navigates away; the apps
 * open an in-app browser and call onClose when the user comes back.
 */
export async function openExternal(url: string, onClose?: () => void) {
  if (!isNativeApp()) {
    window.location.href = url
    return
  }
  const { Browser } = await import('@capacitor/browser')
  if (onClose) {
    const handle = await Browser.addListener('browserFinished', () => {
      handle.remove()
      onClose()
    })
  }
  await Browser.open({ url })
}
