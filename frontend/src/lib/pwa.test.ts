import { describe, expect, it } from 'vitest'
import { dismissedRecently, isIos, isIosSafari, isStandalone, shouldShowBanner } from './pwa'

const IPHONE_SAFARI =
  'Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Mobile/15E148 Safari/604.1'
const IPHONE_CHROME =
  'Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/131.0 Mobile/15E148 Safari/604.1'
const IPAD_DESKTOP_MODE =
  'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Safari/605.1.15'
const ANDROID_CHROME =
  'Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36'
const DAY = 24 * 3600 * 1000

describe('platform detection', () => {
  it('detects iPhone Safari as installable by steps', () => {
    expect(isIos(IPHONE_SAFARI)).toBe(true)
    expect(isIosSafari(IPHONE_SAFARI)).toBe(true)
  })
  it('does not show Safari steps in Chrome on iOS', () => {
    expect(isIos(IPHONE_CHROME)).toBe(true)
    expect(isIosSafari(IPHONE_CHROME)).toBe(false)
  })
  it('treats an iPad in desktop mode as iOS only when it has touch', () => {
    expect(isIos(IPAD_DESKTOP_MODE, 5)).toBe(true)
    expect(isIos(IPAD_DESKTOP_MODE, 0)).toBe(false)
  })
  it('does not treat Android as iOS', () => {
    expect(isIos(ANDROID_CHROME)).toBe(false)
  })
  it('knows when it already runs as an installed app', () => {
    const media = (matches: boolean) => () => ({ matches }) as MediaQueryList
    expect(isStandalone({ matchMedia: media(true), navigator: {} })).toBe(true)
    expect(isStandalone({ matchMedia: media(false), navigator: { standalone: true } })).toBe(true)
    expect(isStandalone({ matchMedia: media(false), navigator: {} })).toBe(false)
  })
})

describe('install banner', () => {
  const now = Date.UTC(2026, 11, 20)
  const base = { installMode: 'native' as const, installed: false, dismissedAt: null, visits: 2, now }

  it('shows on the second visit when the browser can install', () => {
    expect(shouldShowBanner(base)).toBe(true)
  })
  it('waits for a second visit', () => {
    expect(shouldShowBanner({ ...base, visits: 1 })).toBe(false)
  })
  it('hides when the app is installed or not installable', () => {
    expect(shouldShowBanner({ ...base, installed: true })).toBe(false)
    expect(shouldShowBanner({ ...base, installMode: null })).toBe(false)
  })
  it('stays hidden for 14 days after "not now"', () => {
    expect(shouldShowBanner({ ...base, dismissedAt: String(now - 13 * DAY) })).toBe(false)
    expect(shouldShowBanner({ ...base, dismissedAt: String(now - 15 * DAY) })).toBe(true)
  })
  it('ignores a garbage dismissal value', () => {
    expect(dismissedRecently('abc', now)).toBe(false)
  })
})
