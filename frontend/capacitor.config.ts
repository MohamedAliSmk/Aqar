import type { CapacitorConfig } from '@capacitor/cli'

// Store apps wrap the same Vue code as the PWA (docs/MOBILE.md).
//
// The app name and store id are open PRD questions, so they come from the
// environment. The id below is a guess (GUESS): set AQAR_APP_ID before the first
// store upload (it can never change after that), then run `npm run native:sync`,
// which writes it into the android/ and ios/ projects.
export const PLACEHOLDER_APP_ID = 'app.aqar.mobile'
export const PLACEHOLDER_APP_NAME = 'عقار'

const liveUrl = process.env.AQAR_LIVE_URL // dev only: load the Vite dev server

const config: CapacitorConfig = {
  appId: process.env.AQAR_APP_ID || PLACEHOLDER_APP_ID,
  appName: process.env.AQAR_APP_NAME || PLACEHOLDER_APP_NAME,
  webDir: 'dist-native',
  backgroundColor: '#ffffff',
  plugins: {
    SplashScreen: {
      // Hidden by the app once the first screen is ready (src/lib/shell.ts).
      launchAutoHide: false,
      launchShowDuration: 3000,
      backgroundColor: '#0f766e',
      showSpinner: false,
    },
    PushNotifications: {
      presentationOptions: ['badge', 'sound', 'alert'],
    },
  },
  server: liveUrl ? { url: liveUrl, cleartext: liveUrl.startsWith('http:') } : undefined,
}

export default config
