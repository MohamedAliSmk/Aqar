// Voice note recorder on top of MediaRecorder, capped at 2 minutes (PRD FR-1).
// The store apps record the same way, inside the WebView: Android and iOS ask
// for the microphone permission natively (declared in AndroidManifest.xml and
// Info.plist). A native recorder plugin was not used because the one available
// records raw AAC, which the speech-to-text API doesn't accept; WebView
// recording gives webm/opus (Android) and mp4 (iOS), which it does.
import { onBeforeUnmount, ref } from 'vue'
import { isNativeApp } from './native'

export const MAX_SECONDS = 120

function pickMime(): string {
  const options = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4', 'audio/webm']
  return options.find((t) => typeof MediaRecorder !== 'undefined' && MediaRecorder.isTypeSupported(t)) ?? ''
}

export function useRecorder() {
  const recording = ref(false)
  const seconds = ref(0)
  const blob = ref<Blob | null>(null)
  const error = ref('')
  let recorder: MediaRecorder | null = null
  let stream: MediaStream | null = null
  let timer: number | undefined

  const supported = typeof navigator !== 'undefined' && !!navigator.mediaDevices && typeof MediaRecorder !== 'undefined'

  async function start() {
    error.value = ''
    blob.value = null
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch {
      // In the store apps the OS asks once; after a "no" only Settings can change it.
      error.value = isNativeApp()
        ? 'محتاجين إذن الميكروفون عشان نسجّل. افتح إعدادات الموبايل واسمح للتطبيق بالميكروفون.'
        : 'محتاجين إذن الميكروفون عشان نسجّل.'
      return
    }
    const mimeType = pickMime()
    recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined)
    const chunks: BlobPart[] = []
    recorder.ondataavailable = (e) => e.data.size && chunks.push(e.data)
    recorder.onstop = () => {
      blob.value = new Blob(chunks, { type: recorder?.mimeType || mimeType || 'audio/webm' })
      cleanup()
    }
    recorder.start()
    recording.value = true
    seconds.value = 0
    timer = window.setInterval(() => {
      seconds.value += 1
      if (seconds.value >= MAX_SECONDS) stop()
    }, 1000)
  }

  function stop() {
    if (recorder && recorder.state !== 'inactive') recorder.stop()
    recording.value = false
    window.clearInterval(timer)
  }

  function discard() {
    stop()
    blob.value = null
    seconds.value = 0
  }

  function cleanup() {
    stream?.getTracks().forEach((t) => t.stop())
    stream = null
  }

  onBeforeUnmount(() => {
    stop()
    cleanup()
  })

  return { supported, recording, seconds, blob, error, start, stop, discard }
}

export function formatSeconds(s: number) {
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}
