export const TOKEN_KEY = 'perfume_atlas_jwt'

export async function request(path, options = {}) {
  const token = sessionStorage.getItem(TOKEN_KEY)
  const headers = { ...options.headers }
  if (options.body !== undefined) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`
  let response
  try {
    response = await fetch(`/api${path}`, { ...options, headers })
  } catch {
    throw new Error('Cannot connect to the server. Is Docker Compose running?')
  }
  let data
  try { data = await response.json() } catch { data = null }
  if (!response.ok) {
    if (response.status === 401 && path !== '/auth/login' && path !== '/auth/signup') {
      sessionStorage.removeItem(TOKEN_KEY)
      window.dispatchEvent(new Event('auth-expired'))
    }
    const err = new Error(data?.error || data?.message || `HTTP ${response.status}`)
    err.status = response.status
    throw err
  }
  return data
}

export function query(params) {
  const search = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') search.set(key, String(value))
  })
  return search.toString() ? `?${search.toString()}` : ''
}
