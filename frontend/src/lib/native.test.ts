import { afterEach, describe, expect, it, vi } from 'vitest'

const native = { value: false, platform: 'web' }
vi.mock('@capacitor/core', () => ({
  Capacitor: {
    isNativePlatform: () => native.value,
    getPlatform: () => native.platform,
  },
}))

const geo = {
  checkPermissions: vi.fn(),
  requestPermissions: vi.fn(),
  getCurrentPosition: vi.fn(),
}
vi.mock('@capacitor/geolocation', () => ({ Geolocation: geo }))

const camera = { takePhoto: vi.fn(), chooseFromGallery: vi.fn() }
vi.mock('@capacitor/camera', () => ({ Camera: camera, MediaTypeSelection: { Photo: 'photo' } }))

const { apiUrl, mediaUrl, currentPosition, pickPhotos, isNativeBuild } = await import('./native')
const { routeFromData, pushAvailable } = await import('./push')

afterEach(() => {
  native.value = false
  native.platform = 'web'
  vi.clearAllMocks()
  vi.unstubAllGlobals()
})

describe('apiUrl', () => {
  it('leaves paths alone in the PWA build', () => {
    expect(isNativeBuild).toBe(false)
    expect(apiUrl('/api/method/x')).toBe('/api/method/x')
  })

  it('prefixes backend paths in the store build', () => {
    const base = 'https://example.com'
    expect(apiUrl('/api/method/x', base)).toBe('https://example.com/api/method/x')
    expect(apiUrl('/files/a.jpg', base)).toBe('https://example.com/files/a.jpg')
    // Already absolute (R2 photos, Paymob) or protocol-relative: unchanged.
    expect(apiUrl('https://cdn.example.net/a.jpg', base)).toBe('https://cdn.example.net/a.jpg')
    expect(apiUrl('//cdn.example.net/a.jpg', base)).toBe('//cdn.example.net/a.jpg')
  })

  it('mediaUrl keeps empty values', () => {
    expect(mediaUrl(null)).toBeNull()
    expect(mediaUrl('')).toBe('')
    expect(mediaUrl('/files/a.jpg')).toBe('/files/a.jpg')
  })
})

describe('currentPosition', () => {
  it('uses the plugin in the apps and asks for permission first', async () => {
    native.value = true
    geo.checkPermissions.mockResolvedValue({ location: 'prompt', coarseLocation: 'prompt' })
    geo.requestPermissions.mockResolvedValue({ location: 'granted', coarseLocation: 'granted' })
    geo.getCurrentPosition.mockResolvedValue({ coords: { latitude: 30.01, longitude: 31.49 } })
    expect(await currentPosition({ highAccuracy: true })).toEqual({ lat: 30.01, lng: 31.49 })
    expect(geo.requestPermissions).toHaveBeenCalled()
    expect(geo.getCurrentPosition).toHaveBeenCalledWith({ enableHighAccuracy: true, timeout: 10000 })
  })

  it('returns null when the user says no', async () => {
    native.value = true
    geo.checkPermissions.mockResolvedValue({ location: 'denied', coarseLocation: 'denied' })
    geo.requestPermissions.mockResolvedValue({ location: 'denied', coarseLocation: 'denied' })
    expect(await currentPosition()).toBeNull()
    expect(geo.getCurrentPosition).not.toHaveBeenCalled()
  })

  it('falls back to navigator.geolocation on the web', async () => {
    vi.stubGlobal('navigator', {
      geolocation: {
        getCurrentPosition: (ok: (p: unknown) => void) => ok({ coords: { latitude: 1, longitude: 2 } }),
      },
    })
    expect(await currentPosition()).toEqual({ lat: 1, lng: 2 })
    expect(geo.checkPermissions).not.toHaveBeenCalled()
  })

  it('returns null on the web without geolocation', async () => {
    vi.stubGlobal('navigator', {})
    expect(await currentPosition()).toBeNull()
  })
})

describe('pickPhotos', () => {
  it('turns gallery picks into files, up to the limit', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ blob: async () => new Blob(['x'], { type: 'image/jpeg' }) })))
    camera.chooseFromGallery.mockResolvedValue({
      results: [
        { webPath: 'capacitor://localhost/_capacitor_file_/a', metadata: { format: 'jpeg' } },
        { webPath: 'capacitor://localhost/_capacitor_file_/b', metadata: { format: 'png' } },
        { webPath: 'capacitor://localhost/_capacitor_file_/c' },
      ],
    })
    const files = await pickPhotos('gallery', 2)
    expect(files).toHaveLength(2)
    expect(files[0].name).toMatch(/\.jpeg$/)
    expect(files[1].name).toMatch(/\.png$/)
    expect(camera.chooseFromGallery.mock.calls[0][0]).toMatchObject({ limit: 2, allowMultipleSelection: true })
  })

  it('treats cancel as no photos', async () => {
    camera.takePhoto.mockRejectedValue(new Error('User cancelled photos app'))
    expect(await pickPhotos('camera', 5)).toEqual([])
    camera.takePhoto.mockRejectedValue(new Error('Camera permission denied'))
    await expect(pickPhotos('camera', 5)).rejects.toThrow('denied')
  })
})

describe('push', () => {
  it('is off in the PWA build', () => {
    native.value = true
    expect(pushAvailable()).toBe(false)
  })

  it('only follows in-app routes from a notification', () => {
    expect(routeFromData({ route: '/requests/SR-0001' })).toBe('/requests/SR-0001')
    expect(routeFromData({ route: 'https://evil.example' })).toBeNull()
    expect(routeFromData({ route: '//evil.example' })).toBeNull()
    expect(routeFromData({ route: 5 })).toBeNull()
    expect(routeFromData(null)).toBeNull()
  })
})
