// Writes the store id, app name and version into the android/ and ios/ projects.
//
// `cap sync` copies the web build but never touches these, and the app name
// and id are open PRD questions, so they come from the environment:
//   AQAR_APP_ID        store id, e.g. com.example.app (never change after the first upload)
//   AQAR_APP_NAME      name under the icon
//   AQAR_VERSION_NAME  shown in the stores, e.g. 1.0.0
//   AQAR_VERSION_CODE  whole number, +1 for every upload (Play versionCode / iOS build)
// Unset values leave the files as they are. Run by `npm run native:sync`.
import { readFileSync, writeFileSync, existsSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const ID = /^[a-zA-Z][a-zA-Z0-9_]*(\.[a-zA-Z][a-zA-Z0-9_]*)+$/

export function validate({ appId, versionCode, versionName }) {
  if (appId && !ID.test(appId)) throw new Error(`AQAR_APP_ID "${appId}" is not like com.example.app`)
  if (versionCode && !/^[1-9]\d{0,9}$/.test(versionCode)) throw new Error('AQAR_VERSION_CODE must be a whole number')
  if (versionName && !/^\d+(\.\d+){0,2}$/.test(versionName)) throw new Error('AQAR_VERSION_NAME must be like 1.0.0')
}

const xml = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

export function androidGradle(src, { appId, versionCode, versionName }) {
  let out = src
  if (appId) out = out.replace(/applicationId "[^"]*"/, `applicationId "${appId}"`)
  if (versionCode) out = out.replace(/versionCode \d+/, `versionCode ${versionCode}`)
  if (versionName) out = out.replace(/versionName "[^"]*"/, `versionName "${versionName}"`)
  return out
}

export function androidStrings(src, { appId, appName }) {
  let out = src
  if (appName) {
    for (const key of ['app_name', 'title_activity_main']) {
      out = out.replace(new RegExp(`(<string name="${key}">)[^<]*(</string>)`), `$1${xml(appName)}$2`)
    }
  }
  if (appId) {
    for (const key of ['package_name', 'custom_url_scheme']) {
      out = out.replace(new RegExp(`(<string name="${key}">)[^<]*(</string>)`), `$1${appId}$2`)
    }
  }
  return out
}

export function iosProject(src, { appId, versionCode, versionName }) {
  let out = src
  if (appId) out = out.replace(/PRODUCT_BUNDLE_IDENTIFIER = [^;]+;/g, `PRODUCT_BUNDLE_IDENTIFIER = ${appId};`)
  if (versionCode) out = out.replace(/CURRENT_PROJECT_VERSION = [^;]+;/g, `CURRENT_PROJECT_VERSION = ${versionCode};`)
  if (versionName) out = out.replace(/MARKETING_VERSION = [^;]+;/g, `MARKETING_VERSION = ${versionName};`)
  return out
}

export function iosPlist(src, { appName }) {
  if (!appName) return src
  return src.replace(/(<key>CFBundleDisplayName<\/key>\s*<string>)[^<]*(<\/string>)/, `$1${xml(appName)}$2`)
}

const FILES = [
  ['android/app/build.gradle', androidGradle],
  ['android/app/src/main/res/values/strings.xml', androidStrings],
  ['ios/App/App.xcodeproj/project.pbxproj', iosProject],
  ['ios/App/App/Info.plist', iosPlist],
]

export function apply(root, opts) {
  validate(opts)
  const changed = []
  for (const [rel, fn] of FILES) {
    const path = join(root, rel)
    if (!existsSync(path)) continue
    const src = readFileSync(path, 'utf8')
    const out = fn(src, opts)
    if (out !== src) {
      writeFileSync(path, out)
      changed.push(rel)
    }
  }
  return changed
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const env = process.env
  const changed = apply(join(dirname(fileURLToPath(import.meta.url)), '..'), {
    appId: env.AQAR_APP_ID,
    appName: env.AQAR_APP_NAME,
    versionCode: env.AQAR_VERSION_CODE,
    versionName: env.AQAR_VERSION_NAME,
  })
  console.log(changed.length ? `native identity: updated ${changed.join(', ')}` : 'native identity: nothing to change')
}
