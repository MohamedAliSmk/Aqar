// Push notifications in the store apps (FCM on Android, FCM via APNs on iOS).
// The PWA doesn't use push: it keeps the in-app realtime updates and WhatsApp.
//
// Push is off unless the native build was made with AQAR_PUSH=1, because the
// Android app crashes on register() when google-services.json is missing.
// See docs/MOBILE.md for the Firebase setup.
import type { Router } from 'vue-router'
import { call } from './api'
import { isNativeApp, platform } from './native'

export const TOKEN_KEY = 'aqar.push_token'

export function pushAvailable(): boolean {
  return !!__NATIVE_BOOT__?.push && isNativeApp()
}

/** Only in-app paths, so a notification can't send the app to another site. */
export function routeFromData(data: unknown): string | null {
  const route = (data as { route?: unknown } | null)?.route
  if (typeof route !== 'string' || !route.startsWith('/') || route.startsWith('//')) return null
  return route
}

let listening = false

/** Listen for the device token and for taps on notifications. Call once at startup. */
export async function setupPush(router: Router) {
  if (!pushAvailable() || listening) return
  listening = true
  const { PushNotifications } = await import('@capacitor/push-notifications')
  await PushNotifications.addListener('registration', async ({ value }) => {
    localStorage.setItem(TOKEN_KEY, value)
    try {
      await call('aqar.api.device.register', { token: value, platform: platform() })
    } catch {
      // Not signed in any more, or offline: the next launch registers again.
    }
  })
  await PushNotifications.addListener('registrationError', (e) => console.warn('push registration failed', e))
  await PushNotifications.addListener('pushNotificationActionPerformed', ({ notification }) => {
    const route = routeFromData(notification.data)
    if (route) router.push(route)
  })
  if (platform() === 'android') {
    // Android 8+ needs a channel; importance 4 = heads-up.
    await PushNotifications.createChannel({ id: 'default', name: 'الإشعارات', importance: 4 })
  }
}

/**
 * Register this device for the signed-in user.
 * ask=true shows the OS permission prompt (right after login); ask=false only
 * refreshes the token when permission was already given (every app start).
 */
export async function enablePush(ask: boolean): Promise<boolean> {
  if (!pushAvailable()) return false
  const { PushNotifications } = await import('@capacitor/push-notifications')
  let perm = await PushNotifications.checkPermissions()
  if (perm.receive !== 'granted' && ask && perm.receive !== 'denied') {
    perm = await PushNotifications.requestPermissions()
  }
  if (perm.receive !== 'granted') return false
  await PushNotifications.register()
  return true
}

/** Stop notifications for this device. Call before the token is dropped on logout. */
export async function disablePush() {
  const token = localStorage.getItem(TOKEN_KEY)
  if (!token) return
  localStorage.removeItem(TOKEN_KEY)
  try {
    await call('aqar.api.device.unregister', { token })
  } catch {
    // The server drops tokens FCM reports as dead anyway.
  }
}
