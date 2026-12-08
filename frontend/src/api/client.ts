import { apiUrl } from './baseUrl'

export type SessionUser = {
  username: string
  role: string
  auth_type: string
}

export type Device = {
  id: number
  serial_number: string
  device_name?: string | null
  model?: string | null
  location_name?: string | null
  status: string
  last_seen_at?: string | null
  total_punches_received: number
  registered_at: string
  firmware_version?: string | null
  protocol?: string
  is_active?: boolean
  notes?: string | null
  last_heartbeat_at?: string | null
  last_attendance_sync_at?: string | null
  failed_request_count?: number
  last_error_message?: string | null
}

export type Punch = {
  id: number
  employee_code: string
  punch_datetime: string
  received_at?: string
  punch_type: string
  verification_type: string
  device_serial?: string | null
  location_name?: string | null
  device_id: number
}

export type ListResponse<T> = {
  items: T[]
  total: number
  page: number
  page_size: number
}

async function parse<T>(res: Response): Promise<T> {
  if (res.status === 204) return undefined as T
  const body = await res.json().catch(() => ({}))
  if (!res.ok) {
    const detail = (body as { detail?: unknown }).detail
    const message =
      typeof detail === 'string'
        ? detail
        : Array.isArray(detail)
          ? detail.map((d) => (d as { msg?: string }).msg || JSON.stringify(d)).join('; ')
          : res.statusText
    throw new Error(message || `Request failed (${res.status})`)
  }
  return body as T
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const url = apiUrl(path)
  const res = await fetch(url, {
    credentials: 'include',
    ...options,
    headers: {
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...(options.headers || {}),
    },
  })
  if (res.status === 401 && !path.includes('/auth/login')) {
    throw new Error('UNAUTHORIZED')
  }
  return parse<T>(res)
}

export const AuthApi = {
  login: (username: string, password: string) =>
    api<{ access_token: string; username: string }>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  logout: () => api<{ status: string }>('/api/v1/auth/logout', { method: 'POST' }),
  me: () => api<SessionUser>('/api/v1/auth/me'),
  changePassword: (current_password: string, new_password: string, confirm_password: string) =>
    api<{ status: string }>('/api/v1/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({ current_password, new_password, confirm_password }),
    }),
}

export const DevicesApi = {
  list: (location?: string) => {
    const q = new URLSearchParams({ page_size: '200' })
    if (location?.trim()) q.set('location_name', location.trim())
    return api<ListResponse<Device>>(`/api/v1/devices?${q.toString()}`)
  },
  get: (id: number) => api<Device>(`/api/v1/devices/${id}`),
  create: (payload: Record<string, unknown>) =>
    api<Device>('/api/v1/devices', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  update: (id: number, payload: Record<string, unknown>) =>
    api<Device>(`/api/v1/devices/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  remove: (id: number) =>
    api<void>(`/api/v1/devices/${id}`, { method: 'DELETE' }),
  enqueueCommand: (deviceId: number, command_type: string) =>
    api<Record<string, unknown>>(`/api/v1/devices/${deviceId}/commands`, {
      method: 'POST',
      body: JSON.stringify({ command_type }),
    }),
}

export const PunchesApi = {
  live: () =>
    api<ListResponse<Punch>>('/api/v1/integrations/punches/live?page_size=30&live_minutes=120'),
  all: (params: URLSearchParams) =>
    api<ListResponse<Punch>>(`/api/v1/integrations/punches?${params.toString()}`),
}

export const SetupApi = {
  connection: () => api<Record<string, unknown>>('/api/v1/setup/connection-info'),
  hrms: () => api<Record<string, unknown>>('/api/v1/setup/hrms-api'),
}

export type ManagedApiKey = {
  id: number
  name: string
  key_prefix: string
  masked_key: string
  expires_at?: string | null
  is_active: boolean
  is_expired: boolean
  created_by?: string | null
  notes?: string | null
  created_at?: string | null
  last_used_at?: string | null
  revoked_at?: string | null
  api_key?: string
  warning?: string
}

export const ApiKeysApi = {
  list: (includeRevoked = false) =>
    api<{ items: ManagedApiKey[]; total: number }>(
      `/api/v1/api-keys?include_revoked=${includeRevoked ? 'true' : 'false'}`,
    ),
  create: (payload: { name: string; expires_at?: string | null; notes?: string | null }) =>
    api<ManagedApiKey>('/api/v1/api-keys', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  revoke: (id: number) =>
    api<ManagedApiKey>(`/api/v1/api-keys/${id}`, { method: 'DELETE' }),
}
