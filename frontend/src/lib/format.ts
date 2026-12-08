export function formatWhen(value?: string | null) {
  if (!value) return '—'
  try {
    return new Date(value).toLocaleString()
  } catch {
    return value
  }
}

export function formatDate(value?: string | null) {
  if (!value) return '—'
  try {
    return new Date(value).toLocaleDateString()
  } catch {
    return value
  }
}

export function formatTime(value?: string | null) {
  if (!value) return '—'
  try {
    return new Date(value).toLocaleTimeString()
  } catch {
    return value
  }
}
