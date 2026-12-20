import { reactive } from 'vue'
import { call, getToken, setToken } from './api'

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
  return result
}

export async function updateProfile(data: { full_name?: string; role?: AppRole }) {
  session.user = await call<Profile>('aqar.api.account.update_profile', data)
  return session.user
}

export async function logout() {
  try {
    await call('aqar.api.auth.logout')
  } finally {
    setToken(null)
    session.user = null
  }
}
