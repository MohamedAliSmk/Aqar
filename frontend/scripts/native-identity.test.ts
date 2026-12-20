import { describe, expect, it } from 'vitest'
// @ts-expect-error plain .mjs build script without types
import { androidGradle, androidStrings, iosPlist, iosProject, validate } from './native-identity.mjs'

const gradle = `defaultConfig {
        applicationId "app.aqar.mobile"
        versionCode 1
        versionName "1.0"
    }`
const strings = `<resources>
    <string name="app_name">عقار</string>
    <string name="title_activity_main">عقار</string>
    <string name="package_name">app.aqar.mobile</string>
    <string name="custom_url_scheme">app.aqar.mobile</string>
</resources>`
const pbx = `CURRENT_PROJECT_VERSION = 1;
MARKETING_VERSION = 1.0;
PRODUCT_BUNDLE_IDENTIFIER = app.aqar.mobile;
CURRENT_PROJECT_VERSION = 1;
MARKETING_VERSION = 1.0;
PRODUCT_BUNDLE_IDENTIFIER = app.aqar.mobile;`
const plist = `<key>CFBundleDisplayName</key>
	<string>عقار</string>`

const all = { appId: 'eg.example.shaqqa', appName: 'شقة & بيت', versionCode: '7', versionName: '1.2.0' }

describe('native identity', () => {
  it('updates the Android build file', () => {
    const out = androidGradle(gradle, all)
    expect(out).toContain('applicationId "eg.example.shaqqa"')
    expect(out).toContain('versionCode 7')
    expect(out).toContain('versionName "1.2.0"')
  })

  it('updates Android strings, escaping the name', () => {
    const out = androidStrings(strings, all)
    expect(out).toContain('<string name="app_name">شقة &amp; بيت</string>')
    expect(out).toContain('<string name="title_activity_main">شقة &amp; بيت</string>')
    expect(out).toContain('<string name="package_name">eg.example.shaqqa</string>')
  })

  it('updates every iOS build configuration', () => {
    const out = iosProject(pbx, all)
    expect(out.match(/PRODUCT_BUNDLE_IDENTIFIER = eg.example.shaqqa;/g)).toHaveLength(2)
    expect(out.match(/CURRENT_PROJECT_VERSION = 7;/g)).toHaveLength(2)
    expect(out.match(/MARKETING_VERSION = 1.2.0;/g)).toHaveLength(2)
    expect(iosPlist(plist, all)).toContain('<string>شقة &amp; بيت</string>')
  })

  it('leaves files alone when nothing is set', () => {
    expect(androidGradle(gradle, {})).toBe(gradle)
    expect(androidStrings(strings, {})).toBe(strings)
    expect(iosProject(pbx, {})).toBe(pbx)
    expect(iosPlist(plist, {})).toBe(plist)
  })

  it('rejects bad values', () => {
    expect(() => validate({ appId: 'no-dots' })).toThrow()
    expect(() => validate({ appId: 'com.1bad' })).toThrow()
    expect(() => validate({ versionCode: '1.5' })).toThrow()
    expect(() => validate({ versionName: 'v1' })).toThrow()
    expect(() => validate(all)).not.toThrow()
  })
})
