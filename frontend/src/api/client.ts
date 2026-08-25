/**
 * API client — fetch-based.
 */
import { ElMessage } from 'element-plus'

const BASE_URL = '/api/v1'

function getToken(): string | null {
  try { return localStorage.getItem('access_token') || sessionStorage.getItem('access_token') } catch { return null }
}

function getRefreshToken(): string | null {
  try { return localStorage.getItem('refresh_token') || sessionStorage.getItem('refresh_token') } catch { return null }
}

export function isJwtExpired(token: string | null, skewSeconds = 30): boolean {
  if (!token) return true
  try {
    const base64Url = token.split('.')[1] || ''
    const base64 = base64Url.replace(/-/g, '+').replace(/_/g, '/')
    const payload = JSON.parse(atob(base64.padEnd(Math.ceil(base64.length / 4) * 4, '=')))
    if (!payload.exp) return false
    return Date.now() >= (Number(payload.exp) - skewSeconds) * 1000
  } catch {
    return true
  }
}

export async function refreshToken(): Promise<string | null> {
  const rt = getRefreshToken()
  if (!rt) return null
  try {
    const res = await fetch(`${BASE_URL}/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: rt }),
    })
    const data = await res.json()
    if (data.success) {
      localStorage.setItem('access_token', data.data.access_token)
      localStorage.setItem('refresh_token', data.data.refresh_token)
      sessionStorage.setItem('access_token', data.data.access_token)
      sessionStorage.setItem('refresh_token', data.data.refresh_token)
      return data.data.access_token
    }
  } catch { /* */ }
  return null
}

let refreshing: Promise<string | null> | null = null

export async function ensureFreshAccessToken(): Promise<string | null> {
  const token = getToken()
  if (token && !isJwtExpired(token)) return token
  if (!refreshing) refreshing = refreshToken()
  const newToken = await refreshing
  refreshing = null
  return newToken
}

async function request(method: string, url: string, data?: any, params?: Record<string, any>): Promise<any> {
  let path = `${BASE_URL}${url}`
  // Only add trailing slash for simple collection URLs (like /cases, /documents)
  // Sub-resource URLs (like /cases/1/files) should not get a trailing slash
  const segments = url.split('/').filter(Boolean)
  if (method !== 'GET' && segments.length === 1 && !path.endsWith('/')) path += '/'
  const fullUrl = new URL(path, location.origin)
  if (params) Object.entries(params).forEach(([k, v]) => { if (v != null) fullUrl.searchParams.set(k, String(v)) })

  let token = await ensureFreshAccessToken()

  const doFetch = async (tk: string | null) => {
    const headers: Record<string, string> = { 'Content-Type': 'application/json' }
    if (tk) headers['Authorization'] = 'Bearer ' + tk
    const opts: RequestInit = { method, headers }
    if (data && method !== 'GET') opts.body = JSON.stringify(data)
    return fetch(fullUrl.toString(), opts)
  }

  let res = await doFetch(token)

  // Only try refresh on actual API calls (not auth endpoints)
  const isAuthUrl = url.includes('/auth/login') || url.includes('/auth/refresh')
  if (res.status === 401 && token && !isAuthUrl) {
    if (!refreshing) refreshing = refreshToken()
    const newToken = await refreshing
    refreshing = null
    if (newToken) res = await doFetch(newToken)
  }

  const json = await res.json().catch(() => null)
  const shouldNotifyError = !url.includes('/auth/me')
  if (!res.ok && json?.detail && shouldNotifyError) ElMessage.error(json.detail)
  return json
}

const client = {
  get: (url: string, opts?: { params?: Record<string, any> }) =>
    request('GET', url, undefined, opts?.params),
  post: (url: string, data?: any) =>
    request('POST', url, data),
  put: (url: string, data?: any) =>
    request('PUT', url, data),
  delete: (url: string) =>
    request('DELETE', url),
}

export default client
