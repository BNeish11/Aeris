export type Environment = 'live' | 'test'

export type ApiMeta = {
  environment: Environment
  snapshot_id?: string | null
  updated_at?: string | null
  stale: boolean
  provenance: string
}

export type ApiResponse<T> = T & { meta: ApiMeta }

export const baseUrl = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

export async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${baseUrl}${path}`, {
    ...init,
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  if (!response.ok) {
    const detail = await response.text()
    throw new Error(detail || `Backend returned HTTP ${response.status}`)
  }
  return (await response.json()) as T
}

export function login(username: string, password: string) {
  return requestJson<{ authenticated: boolean; actor?: string; role?: string }>('/api/v1/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  })
}

export function logout() {
  return requestJson<{ authenticated: boolean }>('/api/v1/auth/logout', { method: 'POST' })
}

export function getSession() {
  return requestJson<{ authenticated: boolean; actor?: string; role?: string }>('/api/v1/auth/session')
}

export function getOverview(environment: Environment, signal?: AbortSignal) {
  return requestJson<ApiResponse<{ summary: Record<string, number>; health: Record<string, unknown> | null; events: Record<string, unknown>[]; updates: Record<string, unknown>[] }>>(`/api/v1/overview?environment=${environment}`, { signal })
}

export function getOperations(resource: string, environment: Environment, search: string, signal?: AbortSignal) {
  const params = new URLSearchParams({ environment, limit: '100', ...(search ? { search } : {}) })
  return requestJson<ApiResponse<{ data: { items: Record<string, unknown>[]; total: number; limit: number; offset: number } }>>(`/api/v1/operations/${resource}?${params}`, { signal })
}

export function getDisruptions(environment: Environment, signal?: AbortSignal) {
  return requestJson<ApiResponse<{ data: { items: Record<string, unknown>[]; total: number; limit: number; offset: number } }>>(`/api/v1/disruptions?environment=${environment}`, { signal })
}

export function getRecovery(environment: Environment, signal?: AbortSignal) {
  return requestJson<ApiResponse<{ plans: Record<string, unknown>[]; actions: { mutations_enabled: boolean; reason: string } }>>(`/api/v1/recovery?environment=${environment}`, { signal })
}

export function getProgress(environment: Environment, signal?: AbortSignal) {
  return requestJson<ApiResponse<{ tasks: Record<string, unknown>[]; operational_trend: Record<string, unknown>[] }>>(`/api/v1/progress?environment=${environment}`, { signal })
}

export function getAnalytics(environment: Environment, signal?: AbortSignal) {
  return requestJson<ApiResponse<{ snapshots: Record<string, unknown>[]; health_scores: Record<string, unknown>[] }>>(`/api/v1/analytics?environment=${environment}`, { signal })
}

export function getAudit(environment: Environment, signal?: AbortSignal) {
  return requestJson<ApiResponse<{ items: Record<string, unknown>[] }>>(`/api/v1/audit?environment=${environment}`, { signal })
}

export function getAgents(environment: Environment, signal?: AbortSignal) {
  return requestJson<ApiResponse<{ workflows: Record<string, unknown>[]; agents: Record<string, unknown>[]; tools: Record<string, unknown>[] }>>(`/api/v1/agents?environment=${environment}`, { signal })
}

export function getSettings(environment: Environment, signal?: AbortSignal) {
  return requestJson<ApiResponse<{ rules: Record<string, unknown>[]; sources: Record<string, unknown>[]; editable: boolean }>>(`/api/v1/settings?environment=${environment}`, { signal })
}

export function previewCommand(environment: Environment, text: string, targetId?: string) {
  return requestJson<{ interpretation: string; intent_type: string; requires_confirmation: boolean; executable: boolean }>('/api/v1/commands/preview', {
    method: 'POST',
    body: JSON.stringify({ environment, text, target_id: targetId }),
  })
}

export function changeEnvironment(environment: Environment) {
  return requestJson<{ environment: Environment; scenario_id?: string | null }>("/api/v1/environment", {
    method: 'POST',
    body: JSON.stringify({ environment }),
  })
}

export function subscribeToEvents(environment: Environment) {
  return new EventSource(`${baseUrl}/api/v1/system/events?environment=${environment}`, { withCredentials: true })
}
