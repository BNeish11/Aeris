export type Environment = 'live' | 'test'

export type ApiMeta = {
  environment: Environment
  snapshot_id?: string | null
  updated_at?: string | null
  stale: boolean
  provenance: string
}

export type ApiResponse<T> = T & { meta: ApiMeta }

export type RecommendationAction = {
  environment: Environment
  expected_version: number
  idempotency_key: string
  reason: string
}

export const baseUrl = import.meta.env.VITE_API_BASE_URL ?? ''

export async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${baseUrl}${path}`, {
    ...init,
    headers: {
      ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
      ...init?.headers,
    },
  })
  if (!response.ok) {
    const detail = await response.text()
    throw new Error(detail || `Backend returned HTTP ${response.status}`)
  }
  return (await response.json()) as T
}

export function getSystemHealth(signal?: AbortSignal) {
  return requestJson<{ ai_execution_mode: 'offline' | 'active' }>('/api/v1/system/health', { signal })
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
  return requestJson<ApiResponse<{ plans: Record<string, unknown>[]; recommendations: Record<string, unknown>[]; actions: { mutations_enabled: boolean; reason: string } }>>(`/api/v1/recovery?environment=${environment}`, { signal })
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
  return requestJson<ApiResponse<{ workflows: Record<string, unknown>[]; agents: Record<string, unknown>[]; configured_agents: Record<string, unknown>[]; tools: Record<string, unknown>[] }>>(`/api/v1/agents?environment=${environment}`, { signal })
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

export function confirmCommand(payload: { environment: Environment; text: string; target_id: string; expected_version: number; idempotency_key: string; reason: string }) {
  return requestJson<Record<string, unknown>>('/api/v1/commands/confirm', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

function recoveryAction(path: string, payload: object) {
  return requestJson<Record<string, unknown>>(path, { method: 'POST', body: JSON.stringify(payload) })
}

export function approveRecovery(recommendationId: string, payload: RecommendationAction) {
  return recoveryAction(`/api/v1/recovery/${recommendationId}/approve`, payload)
}

export function rejectRecovery(recommendationId: string, payload: RecommendationAction) {
  return recoveryAction(`/api/v1/recovery/${recommendationId}/reject`, payload)
}

export function escalateRecovery(recommendationId: string, payload: RecommendationAction) {
  return recoveryAction(`/api/v1/recovery/${recommendationId}/escalate`, payload)
}

export function executeRecovery(recommendationId: string, payload: RecommendationAction) {
  return recoveryAction(`/api/v1/recovery/${recommendationId}/execute`, payload)
}

export function modifyRecovery(recommendationId: string, payload: RecommendationAction & { details: Record<string, unknown> }) {
  return recoveryAction(`/api/v1/recovery/${recommendationId}/modify`, payload)
}

export function sendRecoveryToDepartment(recommendationId: string, payload: RecommendationAction & { department: string }) {
  return recoveryAction(`/api/v1/recovery/${recommendationId}/send-to-department`, payload)
}

export function requestAnalysis(environment: Environment, candidateId: string, reason: string) {
  return requestJson<Record<string, unknown>>('/api/v1/recovery/request-analysis', {
    method: 'POST',
    body: JSON.stringify({ environment, candidate_id: candidateId, reason }),
  })
}

export function updateTask(taskId: string, payload: { environment: Environment; status: 'pending' | 'in_progress' | 'blocked' | 'completed'; evidence?: string[]; blocker?: string }) {
  return requestJson<Record<string, unknown>>(`/api/v1/progress/tasks/${taskId}`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function resetScenario(seed?: number, scenario?: string) {
  return requestJson<{ environment: 'test'; snapshot_id: string; scenario: string; audit_retained: boolean }>('/api/v1/scenarios/reset', {
    method: 'POST',
    body: JSON.stringify({
      environment: 'test',
      ...(seed === undefined ? {} : { seed }),
      ...(scenario === undefined ? {} : { scenario }),
    }),
  })
}

export function changeEnvironment(environment: Environment) {
  return requestJson<{ environment: Environment; scenario_id?: string | null }>("/api/v1/environment", {
    method: 'POST',
    body: JSON.stringify({ environment }),
  })
}

export function subscribeToEvents(environment: Environment) {
  return new EventSource(`${baseUrl}/api/v1/system/events?environment=${environment}`)
}

export type AiActivityEntry = {
  seq: number
  environment: Environment
  timestamp: string
  type: 'workflow_started' | 'tool_completed' | 'agent_started' | 'agent_completed' | 'agent_failed' | 'workflow_completed' | 'workflow_failed'
  role?: string
  model?: string
  reasoning?: string
  tool_name?: string
  call_count?: number
  max_calls?: number
  input_tokens?: number | null
  output_tokens?: number | null
  error?: string
  roles_completed?: number
  eligible_count?: number
  event_id?: string
}

export function subscribeToAiActivity(environment: Environment) {
  return new EventSource(`${baseUrl}/api/v1/ai/activity?environment=${environment}`)
}

export function runActiveAnalysis(environment: Environment, eventId: string) {
  return requestJson<{ environment: Environment; event_id: string; execution_mode: string; executable: boolean; eligible_candidate_ids: string[]; explanation: string }>('/api/v1/ai/workflows/active', {
    method: 'POST',
    body: JSON.stringify({ environment, event_id: eventId, approve_model_calls: true }),
  })
}
