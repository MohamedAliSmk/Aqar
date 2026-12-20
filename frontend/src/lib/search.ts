// Unit search, the unit page, contact and favorites (PRD FR-2, Phase 4).
import { call } from './api'
import { uploadMedia, type Purpose } from './listing'

export type Sort = 'newest' | 'cheapest' | 'nearest'

/** Filters as they live in the /search URL (all strings, so they survive reloads and sharing). */
export interface Filters {
  purpose?: Purpose
  districts?: string
  city?: string
  property_type?: string
  price_min?: string
  price_max?: string
  area_min?: string
  area_max?: string
  bedrooms_min?: string
  bedrooms_max?: string
  finishing?: string
  furnished?: string
  q?: string
  sort?: Sort
}

export const FILTER_KEYS: (keyof Filters)[] = [
  'purpose',
  'districts',
  'city',
  'property_type',
  'price_min',
  'price_max',
  'area_min',
  'area_max',
  'bedrooms_min',
  'bedrooms_max',
  'finishing',
  'furnished',
  'q',
  'sort',
]

export interface UnitCard {
  name: string
  title: string
  district: string | null
  city: string | null
  compound: string | null
  property_type: string | null
  finishing: string | null
  floor: number | null
  area_sqm: number | null
  bedrooms: number | null
  bathrooms: number | null
  purposes: Purpose[]
  rent_price: number | null
  sale_price: number | null
  furnished: boolean
  has_owner: boolean
  listings_count: number
  published_at: number
  cover: string | null
  lat: number | null
  lng: number | null
  distance_m?: number
}

export interface SearchResult {
  results: UnitCard[]
  total: number
  page: number
  page_size: number
  pages: number
}

export function searchUnits(params: Record<string, string | number | undefined>) {
  const clean = Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== undefined && v !== '' && v !== null),
  ) as Record<string, string>
  return call<SearchResult>('aqar.api.search.units', clean, { get: true })
}

// --- free text / voice -> filters ---------------------------------------------

export interface ParsedFilters {
  purpose?: Purpose
  property_type?: string
  districts?: string[]
  city?: string
  price_min?: number
  price_max?: number
  area_min?: number
  area_max?: number
  bedrooms_min?: number
  bedrooms_max?: number
  finishing?: string[]
  furnished?: boolean
  summary?: string
}

interface ParseState {
  token: string
  status: 'queued' | 'running' | 'done' | 'failed'
  error?: string
  transcript?: string
  filters?: ParsedFilters
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))

/** Send a sentence (and/or a voice note) and wait for the AI's filters. */
export async function parseQuery(input: { text?: string; audio?: Blob; audio_url?: string }): Promise<ParsedFilters> {
  let audio_url = input.audio_url
  if (input.audio && !audio_url) audio_url = await uploadMedia(input.audio, 'audio', 'search.webm')
  const { token } = await call<{ token: string }>('aqar.api.search.parse_query', {
    text: input.text || undefined,
    audio_url,
  })
  for (let i = 0; i < 60; i++) {
    await sleep(i < 5 ? 600 : 1000)
    const state = await call<ParseState>('aqar.api.search.parse_status', { token }, { get: true })
    if (state.status === 'done') return state.filters ?? {}
    if (state.status === 'failed') throw new Error(state.error || 'معرفناش نفهم طلبك.')
  }
  throw new Error('الطلب خد وقت طويل. جرّب تاني.')
}

/** AI filters -> URL query for /search. */
export function filtersToQuery(f: ParsedFilters, text?: string): Filters {
  const q: Filters = {}
  if (f.purpose) q.purpose = f.purpose
  if (f.property_type) q.property_type = f.property_type
  if (f.districts?.length) q.districts = f.districts.join(',')
  if (f.city) q.city = f.city
  for (const k of ['price_min', 'price_max', 'area_min', 'area_max', 'bedrooms_min', 'bedrooms_max'] as const) {
    if (f[k] !== undefined && f[k] !== null) q[k] = String(f[k])
  }
  if (f.finishing?.length) q.finishing = f.finishing.join(',')
  if (f.furnished !== undefined && f.furnished !== null) q.furnished = f.furnished ? '1' : '0'
  // Nothing understood: fall back to plain text matching on place names.
  if (!Object.keys(q).length && text) q.q = text
  return q
}

// --- unit page ----------------------------------------------------------------

export interface Advertiser {
  listing: string
  role: 'owner' | 'broker'
  display_name: string
  purpose: Purpose
  price_egp: number
  payment: string | null
  deposit_egp: number | null
  furnished: boolean
  title: string
  description: string
  published_on: string
  images: string[]
  is_mine: boolean
}

export interface UnitDetail {
  name: string
  title: string
  description: string
  governorate: string | null
  city: string | null
  district: string | null
  compound: string | null
  floor: number | null
  property_type: string | null
  finishing: string | null
  area_sqm: number | null
  bedrooms: number | null
  bathrooms: number | null
  lat: number | null
  lng: number | null
  amenities: string[]
  purposes: Purpose[]
  images: string[]
  advertisers: Advertiser[]
  is_favorite: boolean
}

export function getUnit(name: string) {
  return call<UnitDetail>('aqar.api.unit.get', { name }, { get: true })
}

export function contact(listing: string, channel: 'call' | 'whatsapp') {
  return call<{ phone: string; tel_url: string; whatsapp_url: string }>('aqar.api.unit.contact', {
    listing,
    channel,
  })
}

export function toggleFavorite(unit: string) {
  return call<{ unit: string; favorite: boolean }>('aqar.api.favorite.toggle', { unit })
}

export function myFavorites() {
  return call<{ results: UnitCard[]; unavailable: string[] }>('aqar.api.favorite.mine', {}, { get: true })
}

export function updateListingStatus(listing: string, action: 'renew' | 'stop' | 'rented') {
  return call<{ listing: string; status: string; expires_on?: string; unit_closed?: boolean }>(
    'aqar.api.listing.update_status',
    { listing, action },
  )
}

// --- formatting -----------------------------------------------------------------

const nf = new Intl.NumberFormat('ar-EG')

export function formatPrice(n: number | null | undefined): string {
  if (!n) return ''
  if (n >= 1_000_000) return `${nf.format(Math.round(n / 100_000) / 10)} مليون`
  if (n >= 1000 && n % 1000 === 0) return `${nf.format(n / 1000)} ألف`
  return nf.format(n)
}

/** "15 ألف ج.م / شهر" for rent, "3 مليون ج.م" for sale. */
export function cardPrice(u: Pick<UnitCard, 'rent_price' | 'sale_price'>, purpose?: Purpose): string {
  const rent = u.rent_price ? `${formatPrice(u.rent_price)} ج.م / شهر` : ''
  const sale = u.sale_price ? `${formatPrice(u.sale_price)} ج.م` : ''
  if (purpose === 'rent') return rent
  if (purpose === 'sale') return sale
  return [rent, sale].filter(Boolean).join(' · ')
}

export function place(u: { district: string | null; compound?: string | null; city: string | null }): string {
  return [u.compound, u.district, u.city].filter(Boolean).join('، ')
}

export function formatNumber(n: number | null | undefined): string {
  return n === null || n === undefined ? '' : nf.format(n)
}
