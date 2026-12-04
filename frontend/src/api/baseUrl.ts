/** API origin for bucket-hosted SPA. Empty = same-origin relative paths. */
export function apiBaseUrl(): string {
  const raw = (import.meta.env.VITE_API_BASE_URL as string | undefined) || ''
  return raw.replace(/\/$/, '')
}

export function apiUrl(path: string): string {
  const base = apiBaseUrl()
  if (!base) return path
  if (path.startsWith('http://') || path.startsWith('https://')) return path
  return `${base}${path.startsWith('/') ? path : `/${path}`}`
}
