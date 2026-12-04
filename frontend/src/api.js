const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || ''

export async function apiRequest(path, options = {}) {
  let response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers: { Accept: 'application/json', ...options.headers },
    })
  } catch {
    throw new Error('Cannot reach the InfraPulse API. Check that the backend is running.')
  }

  const body = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = body?.detail
    const message = typeof detail === 'string'
      ? detail
      : detail?.message || `Request failed with status ${response.status}`
    const error = new Error(message)
    error.status = response.status
    error.body = body
    throw error
  }
  return body
}

export const fetchHealth = () => apiRequest('/health')
export const fetchContainers = () => apiRequest('/containers/')
export function fetchContainerLogs(name, tail = 200) {
  const query = new URLSearchParams({ tail: String(tail) })
  return apiRequest(`/containers/${encodeURIComponent(name)}/logs?${query}`)
}
export const fetchMetrics = () => apiRequest('/metrics/')
export const fetchActiveAlerts = () => apiRequest('/api/alerts/active')
export const fetchAlertHistory = () => apiRequest('/api/alerts/history')

export function fetchMetricHistory(containerId, period) {
  const query = new URLSearchParams({ container_id: containerId, period })
  return apiRequest(`/api/metrics/history?${query}`)
}

export function fetchMetricRankings(metric, period) {
  const query = new URLSearchParams({ metric, period })
  return apiRequest(`/api/metrics/rankings?${query}`)
}

export function manageContainer(name, action) {
  return apiRequest(`/containers/${encodeURIComponent(name)}/${action}`, { method: 'POST' })
}
