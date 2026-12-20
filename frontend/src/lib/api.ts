import { apiUrl } from './native'

// Small fetch wrapper for whitelisted aqar methods.
// Sends the OTP token as `Authorization: token key:secret` when signed in.

const TOKEN_KEY = 'aqar.token'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export class ApiError extends Error {
  constructor(
    message: string,
    public excType: string | null,
    public status: number,
  ) {
    super(message)
  }
}

// Frappe puts user-facing messages in `_server_messages` (a JSON string of JSON strings).
function serverMessage(body: any): string | null {
  try {
    const list = JSON.parse(body?._server_messages ?? '[]') as string[]
    const msgs = list.map((m) => {
      const parsed = JSON.parse(m)
      return typeof parsed === 'string' ? parsed : parsed.message
    })
    return msgs.filter(Boolean).join('\n') || null
  } catch {
    return null
  }
}

export async function call<T>(
  method: string,
  params: Record<string, unknown> = {},
  { get = false }: { get?: boolean } = {},
): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  const token = getToken()
  if (token) headers.Authorization = `token ${token}`

  let url = `/api/method/${method}`
  const init: RequestInit = { method: get ? 'GET' : 'POST', headers }
  if (get) {
    const qs = new URLSearchParams(params as Record<string, string>).toString()
    if (qs) url += `?${qs}`
  } else {
    headers['Content-Type'] = 'application/json'
    init.body = JSON.stringify(params)
  }

  let res: Response
  try {
    res = await fetch(apiUrl(url), init)
  } catch {
    throw new ApiError('مفيش اتصال بالإنترنت. جرّب تاني.', null, 0)
  }
  const body = await res.json().catch(() => ({}))
  if (!res.ok) {
    if (res.status === 401 || body.exc_type === 'AuthenticationError') {
      // A dead token (e.g. after logout on another device) shouldn't stick around.
      if (token && method !== 'aqar.api.auth.verify_otp') setToken(null)
    }
    const fallback =
      res.status === 429 ? 'طلبات كتير. استنى شوية وجرّب تاني.' : 'حصلت مشكلة. جرّب تاني.'
    throw new ApiError(serverMessage(body) ?? fallback, body.exc_type ?? null, res.status)
  }
  return body.message as T
}
