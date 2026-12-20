// دوّرلي: paid search requests worked by our team (PRD FR-3, screens 8 and 9).
import { call } from './api'
import type { Purpose } from './listing'
import type { UnitCard } from './search'
import { openExternal } from './native'

export type RequestStatus =
  | 'new'
  | 'paid'
  | 'searching'
  | 'shortlisted'
  | 'viewing'
  | 'closed_won'
  | 'closed_lost'
  | 'refunded'

export interface PaymentState {
  name: string
  status: 'pending' | 'paid' | 'failed' | 'refund_pending' | 'refunded'
  amount: number
  gateway: 'paymob' | 'test'
  checkout_url: string | null
  error: boolean
}

export interface Suggestion {
  name: string
  status: 'sent' | 'accepted' | 'rejected' | 'viewed'
  unit: string | null
  card: UnitCard | null
  available: boolean
  notes: string | null
  seeker_note: string | null
  sent_at: string
}

export interface DawarlyRequest {
  name: string
  status: RequestStatus
  status_label: string
  purpose: Purpose
  districts: string[]
  budget_min: number | null
  budget_max: number | null
  bedrooms_min: number | null
  move_in_by: string | null
  summary: string | null
  fee_paid: boolean
  fee_egp: number
  sla_due: string | null
  first_suggestion_at: string | null
  can_extend: boolean
  refund_pending: boolean
  payment: PaymentState | null
  creation: string
  suggestions?: Suggestion[]
  suggestions_count?: number
}

export interface RequestForm {
  purpose: Purpose
  districts: string[]
  budget_min?: number | null
  budget_max: number | null
  bedrooms_min?: number | null
  move_in_by?: string | null
  raw_text?: string
  summary?: string
  audio_url?: string
}

export const OPEN_STATUSES: RequestStatus[] = ['paid', 'searching', 'shortlisted', 'viewing']

export const STATUS_CLASS: Record<RequestStatus, string> = {
  new: 'bg-surface-amber-1 text-ink-gray-8',
  paid: 'bg-surface-blue-1 text-ink-blue-7',
  searching: 'bg-surface-blue-1 text-ink-blue-7',
  shortlisted: 'bg-surface-green-2 text-ink-green-7',
  viewing: 'bg-surface-green-2 text-ink-green-7',
  closed_won: 'bg-surface-green-2 text-ink-green-7',
  closed_lost: 'bg-surface-gray-2 text-ink-gray-6',
  refunded: 'bg-surface-gray-2 text-ink-gray-6',
}

export function requestInfo() {
  return call<{ fee_egp: number; sla_hours: number }>('aqar.api.request.info', {}, { get: true })
}

export function createRequest(form: RequestForm) {
  return call<DawarlyRequest>('aqar.api.request.create', { ...form })
}

export function getRequest(name: string) {
  return call<DawarlyRequest>('aqar.api.request.get', { name }, { get: true })
}

export function myRequests() {
  return call<{ requests: DawarlyRequest[] }>('aqar.api.request.mine', {}, { get: true })
}

export function payRequest(name: string) {
  return call<DawarlyRequest>('aqar.api.request.pay', { name })
}

export function respond(suggestion: string, action: 'accept' | 'reject', note?: string) {
  return call<DawarlyRequest>('aqar.api.request.respond', { suggestion, action, note })
}

export function extendRequest(name: string) {
  return call<DawarlyRequest>('aqar.api.request.extend', { name })
}

export function cancelRequest(name: string) {
  return call<DawarlyRequest>('aqar.api.request.cancel', { name })
}

export function paymentStatus(name: string) {
  return call<PaymentState & { reference_name: string }>('aqar.api.payment.status', { name }, { get: true })
}

export function testComplete(name: string, outcome: 'paid' | 'failed') {
  return call<PaymentState & { reference_name: string }>('aqar.api.payment.test_complete', { name, outcome })
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))

/** Wait for the request's checkout link (Paymob makes it in a background job). */
export async function waitForCheckout(req: DawarlyRequest): Promise<string> {
  let state = req.payment
  for (let i = 0; i < 30; i++) {
    if (state?.checkout_url) return state.checkout_url
    if (!state || state.status !== 'pending' || state.error) break
    await sleep(1000)
    state = await paymentStatus(state.name)
  }
  throw new Error('معرفناش نفتح صفحة الدفع. جرّب تاني.')
}

/**
 * Go to the checkout: our own fake page in test mode, Paymob otherwise.
 * In the store apps Paymob opens in an in-app browser; onClose reloads the request.
 */
export function openCheckout(url: string, router: { push: (to: string) => unknown }, onClose?: () => void) {
  if (url.startsWith('/m/')) router.push(url.slice(2))
  else openExternal(url, onClose)
}

export function formatMoney(n: number | null | undefined) {
  return n ? Math.round(n).toLocaleString('ar-EG') : ''
}
/** One line describing a request when the AI gave no summary. */
export function describe(r: DawarlyRequest): string {
  const parts = [r.bedrooms_min ? `شقة ${r.bedrooms_min} أوض` : 'شقة', r.purpose === 'rent' ? 'للإيجار' : 'للشراء']
  if (r.districts.length) parts.push(`في ${r.districts.join('، ')}`)
  if (r.budget_max) parts.push(`لحد ${formatMoney(r.budget_max)} ج.م`)
  return parts.join(' ')
}
