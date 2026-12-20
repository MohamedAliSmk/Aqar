import { reactive } from 'vue'
import { call, getToken, setToken } from './api'
import { disablePush, enablePush, TOKEN_KEY as PUSH_TOKEN_KEY } from './push'

export type AppRole = 'seeker' | 'owner' | 'broker'

export interface Profile {
  phone: string
  full_name: string
  role: AppRole
  verified: boolean
  active_listings_count: number
}

export interface VerifyResult {
  token: string
  is_new: boolean
  user: Profile
}

export const session = reactive({
  user: null as Profile | null,
  loaded: false,
})

export function isLoggedIn() {
  return !!getToken()
}

/** Load the profile once per page load; clears a token the server rejects. */
export async function loadSession(): Promise<Profile | null> {
  if (session.loaded) return session.user
  if (getToken()) {
    try {
      session.user = await call<Profile>('aqar.api.auth.me', {}, { get: true })
      // Store apps: refresh the push token silently (no prompt on app start).
      enablePush(false).catch(() => {})
    } catch {
      setToken(null)
      session.user = null
    }
  }
  session.loaded = true
  return session.user
}

export function sendOtp(phone: string) {
  return call<{ phone: string; expires_in: number; sends_left: number }>(
    'aqar.api.auth.send_otp',
    { phone },
  )
}

export async function verifyOtp(phone: string, code: string) {
  const result = await call<VerifyResult>('aqar.api.auth.verify_otp', { phone, code })
  setToken(result.token)
  session.user = result.user
  session.loaded = true
  // Store apps: ask for notification permission right after login.
  enablePush(true).catch(() => {})
  return result
}

export async function updateProfile(data: { full_name?: string; role?: AppRole }) {
  session.user = await call<Profile>('aqar.api.account.update_profile', data)
  return session.user
}

/** Store requirement: delete the account from inside the app (see aqar/auth/deletion.py). */
export async function deleteAccount() {
  // The server drops this phone's push registration with the account.
  await call('aqar.api.account.delete_account', { confirm: 'DELETE' })
  localStorage.removeItem(PUSH_TOKEN_KEY)
  setToken(null)
  session.user = null
}

export async function logout() {
  try {
    await disablePush()
    await call('aqar.api.auth.logout')
  } finally {
    setToken(null)
    session.user = null
  }
}
