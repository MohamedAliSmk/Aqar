// Native app shell: Android back button and the splash screen.
import type { Router } from 'vue-router'
import { isNativeApp } from './native'

export async function setupNativeShell(router: Router) {
  if (!isNativeApp()) return
  const { App } = await import('@capacitor/app')
  // Android hardware back: go back in the app, and leave it from the first screen.
  await App.addListener('backButton', ({ canGoBack }) => {
    if (canGoBack && window.history.length > 1) router.back()
    else App.exitApp()
  })
  await router.isReady()
  const { SplashScreen } = await import('@capacitor/splash-screen')
  await SplashScreen.hide()
}
