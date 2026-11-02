/**
 * שכבת תקשורת יחידה מול ה-API.
 * כל בקשה עוברת דרך /api ← Vite מפנה אותה לשרת ה-FastAPI (ב-dev),
 * או שהשרת מגיש את האתר עצמו (בפרודקשן).
 */

const API_PREFIX = '/api'

const TOKEN_KEY = 'smart_stay_admin_token'

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
    this.name = 'ApiError'
  }
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  if (options.body && typeof options.body === 'string') {
    headers.set('Content-Type', 'application/json')
  }

  const token = getToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)

  let response: Response
  try {
    response = await fetch(`${API_PREFIX}${path}`, { ...options, headers })
  } catch {
    throw new ApiError(0, 'לא ניתן להתחבר לשרת. בדקו את החיבור ונסו שוב.')
  }

  if (response.status === 401 && path.startsWith('/admin') && path !== '/admin/login') {
    setToken(null)
    window.dispatchEvent(new Event('smart-stay:unauthorized'))
  }

  if (!response.ok) {
    let message = `שגיאה (${response.status})`
    try {
      const body = await response.json()
      if (typeof body.detail === 'string') message = body.detail
      else if (Array.isArray(body.detail)) message = body.detail.map((d: { msg?: string }) => d.msg).join(', ')
    } catch {
      // גוף השגיאה אינו JSON — נשארים עם ההודעה הכללית
    }
    throw new ApiError(response.status, message)
  }

  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

/** הורדת קובץ בינארי (למשל Excel) עם שם קובץ ידידותי. */
async function download(path: string, filename: string): Promise<void> {
  const headers = new Headers()
  const token = getToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)

  let response: Response
  try {
    response = await fetch(`${API_PREFIX}${path}`, { headers })
  } catch {
    throw new ApiError(0, 'לא ניתן להתחבר לשרת. בדקו את החיבור ונסו שוב.')
  }

  if (!response.ok) {
    let message = `שגיאה (${response.status})`
    try {
      const body = await response.json()
      if (typeof body.detail === 'string') message = body.detail
    } catch {
      // אין גוף JSON — נשארים עם ההודעה הכללית
    }
    throw new ApiError(response.status, message)
  }

  const blob = await response.blob()
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) }),
  put: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: 'PUT', body: body === undefined ? undefined : JSON.stringify(body) }),
  delete: <T>(path: string) => request<T>(path, { method: 'DELETE' }),
  download,
}
