// Listing creation: media upload, AI parse, review and publish (PRD FR-1).
import { ApiError, call, getToken } from './api'
import { apiUrl } from './native'

export type Purpose = 'rent' | 'sale'
export type ParseStatus = 'queued' | 'transcribing' | 'extracting' | 'done' | 'failed'

export interface Draft {
  purpose: Purpose | null
  property_type: string | null
  governorate: string | null
  city: string | null
  district: string | null
  compound: string | null
  area_sqm: number | null
  bedrooms: number | null
  bathrooms: number | null
  floor: number | null
  finishing: string | null
  furnished: boolean | null
  price_egp: number | null
  payment: string | null
  deposit_egp: number | null
  amenities: string[]
  advertiser_role: string | null
  title: string
  description: string
  confidence: Record<string, number>
  missing_fields: string[]
  low_confidence: string[]
}

export interface Question {
  field: keyof Draft
  question: string
}

export interface ParseState {
  listing: string
  status: ParseStatus
  error: string | null
  purpose: Purpose
  transcript: string
  draft?: Draft
  questions?: Question[]
}

export interface MyListing {
  name: string
  title: string | null
  status: 'draft' | 'review' | 'active' | 'expired' | 'removed'
  purpose: Purpose
  price_egp: number | null
  payment: string | null
  cover: string | null
  district: string | null
  unit: string | null
  expires_on: string | null
  creation: string
}

type UploadTarget =
  | { mode: 'frappe' }
  | { mode: 'r2'; upload_url: string; method: string; headers: Record<string, string>; file_url: string }

const MAX_IMAGE_WIDTH = 1600

/** Resize to at most 1600px wide and re-encode as JPEG (PRD FR-1). */
export async function compressImage(file: File): Promise<Blob> {
  const bitmap = await createImageBitmap(file)
  const scale = Math.min(1, MAX_IMAGE_WIDTH / bitmap.width)
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(bitmap.width * scale)
  canvas.height = Math.round(bitmap.height * scale)
  canvas.getContext('2d')!.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
  bitmap.close()
  return new Promise((resolve, reject) =>
    canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('compress failed'))), 'image/jpeg', 0.82),
  )
}

/** Upload one photo or voice note; returns the file_url to send to the API. */
export async function uploadMedia(blob: Blob, kind: 'image' | 'audio', filename: string): Promise<string> {
  const contentType = blob.type.split(';')[0] || (kind === 'image' ? 'image/jpeg' : 'audio/webm')
  const target = await call<UploadTarget>('aqar.api.listing.upload_media', {
    kind,
    content_type: contentType,
    size: blob.size,
  })

  if (target.mode === 'r2') {
    const res = await fetch(target.upload_url, { method: target.method, headers: target.headers, body: blob })
    if (!res.ok) throw new ApiError('الرفع فشل. جرّب تاني.', null, res.status)
    return target.file_url
  }

  // Development: Frappe's own upload endpoint. Photos are public (they're shown in the
  // ad, and <img> can't send the token header); voice notes stay private.
  const form = new FormData()
  form.append('file', blob, filename)
  form.append('is_private', kind === 'audio' ? '1' : '0')
  const headers: Record<string, string> = { Accept: 'application/json' }
  const token = getToken()
  if (token) headers.Authorization = `token ${token}`
  const res = await fetch(apiUrl('/api/method/upload_file'), { method: 'POST', headers, body: form })
  const body = await res.json().catch(() => ({}))
  if (!res.ok || !body.message?.file_url) throw new ApiError('الرفع فشل. جرّب تاني.', null, res.status)
  return body.message.file_url as string
}

export function startParse(params: { purpose?: Purpose; text?: string; audio_url?: string; listing?: string }) {
  return call<{ listing: string; job_id: string; status: ParseStatus }>('aqar.api.listing.parse', params)
}

export function parseStatus(listing: string) {
  return call<ParseState>('aqar.api.listing.parse_status', { listing }, { get: true })
}

export interface PublishData extends Omit<Draft, 'confidence' | 'missing_fields' | 'low_confidence'> {
  lat: number
  lng: number
  images: string[]
  cover_index: number
}

export type DedupDecision = 'new_unit' | 'attach_to_unit' | 'manual_review' | 'block_same_advertiser'

/** An existing unit the new listing may duplicate (no other advertiser's details). */
export interface UnitSummary {
  name: string
  district: string | null
  city: string | null
  compound: string | null
  bedrooms: number | null
  area_sqm: number | null
  floor: number | null
  cover: string | null
  listings: number
}

export interface DedupState {
  listing: string
  status: 'queued' | 'running' | 'done' | 'failed' | null
  error: string | null
  decision?: DedupDecision
  unit?: UnitSummary | null
  own_listing?: string | null
}

/** Start the duplicate check (background job) for the reviewed data. */
export function checkDuplicates(listing: string, data: PublishData) {
  return call<{ listing: string; job_id: string; status: string }>('aqar.api.listing.check_duplicates', {
    listing,
    data,
  })
}

export function dedupStatus(listing: string) {
  return call<DedupState>('aqar.api.listing.dedup_status', { listing }, { get: true })
}

/** Publish after the check, with the same data (the role and price may change). */
export function publish(listing: string, data: PublishData) {
  return call<{
    listing: string
    unit: string
    status: 'active' | 'review'
    decision: DedupDecision
    expires_on: string | null
  }>('aqar.api.listing.publish', { listing, data })
}

export function myListings() {
  return call<MyListing[]>('aqar.api.listing.mine', {}, { get: true })
}

// Photos picked on the input screen, kept per draft so the review screen has them.
const PHOTOS_KEY = (listing: string) => `aqar.draft_photos.${listing}`

export function savePhotos(listing: string, urls: string[]) {
  sessionStorage.setItem(PHOTOS_KEY(listing), JSON.stringify(urls))
}

export function loadPhotos(listing: string): string[] {
  try {
    return JSON.parse(sessionStorage.getItem(PHOTOS_KEY(listing)) ?? '[]')
  } catch {
    return []
  }
}

export function clearPhotos(listing: string) {
  sessionStorage.removeItem(PHOTOS_KEY(listing))
}

// Arabic labels for the review screen. Keys match apps/aqar/aqar/listings/fields.py.
export const LABELS: Record<string, string> = {
  purpose: 'الغرض',
  property_type: 'نوع الوحدة',
  governorate: 'المحافظة',
  city: 'المدينة',
  district: 'المنطقة / الحي',
  compound: 'الكمبوند',
  area_sqm: 'المساحة (متر)',
  bedrooms: 'أوض النوم',
  bathrooms: 'الحمامات',
  floor: 'الدور',
  finishing: 'التشطيب',
  furnished: 'مفروشة',
  price_egp: 'السعر (جنيه)',
  payment: 'طريقة الدفع',
  deposit_egp: 'التأمين / المقدم (جنيه)',
  advertiser_role: 'إنت',
}

export const OPTIONS: Record<string, { value: string; label: string }[]> = {
  purpose: [
    { value: 'rent', label: 'إيجار' },
    { value: 'sale', label: 'بيع' },
  ],
  property_type: [
    { value: 'apartment', label: 'شقة' },
    { value: 'duplex', label: 'دوبلكس' },
    { value: 'studio', label: 'استوديو' },
    { value: 'villa', label: 'فيلا' },
    { value: 'chalet', label: 'شاليه' },
  ],
  finishing: [
    { value: 'super_lux', label: 'سوبر لوكس' },
    { value: 'full', label: 'تشطيب كامل' },
    { value: 'semi', label: 'نص تشطيب' },
    { value: 'none', label: 'على الطوب' },
  ],
  payment: [
    { value: 'monthly', label: 'شهري' },
    { value: 'yearly', label: 'سنوي' },
    { value: 'cash', label: 'كاش' },
    { value: 'installments', label: 'تقسيط' },
  ],
  advertiser_role: [
    { value: 'owner', label: 'المالك' },
    { value: 'broker', label: 'سمسار / وسيط' },
  ],
}

export const AMENITIES: { value: string; label: string }[] = [
  { value: 'elevator', label: 'أسانسير' },
  { value: 'parking', label: 'جراج' },
  { value: 'security', label: 'أمن' },
  { value: 'garden', label: 'جنينة' },
  { value: 'balcony', label: 'بلكونة' },
  { value: 'pool', label: 'حمام سباحة' },
  { value: 'gym', label: 'جيم' },
  { value: 'central_ac', label: 'تكييف مركزي' },
  { value: 'natural_gas', label: 'غاز طبيعي' },
  { value: 'landline', label: 'تليفون أرضي' },
  { value: 'kitchen_appliances', label: 'أجهزة مطبخ' },
  { value: 'sea_view', label: 'فيو بحر' },
]

export const PARSE_STEPS: Record<ParseStatus, string> = {
  queued: 'بنجهّز...',
  transcribing: 'بنسمع الفويس...',
  extracting: 'بنطلّع بيانات الشقة...',
  done: 'خلصنا',
  failed: 'حصلت مشكلة',
}
