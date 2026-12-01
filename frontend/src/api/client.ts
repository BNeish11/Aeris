export type ApiError = {
  code: string
  message: string
  correlationId?: string
}

export async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const baseUrl = import.meta.env.VITE_API_BASE_URL ?? ''
  const response = await fetch(`${baseUrl}${path}`, { signal })
  if (!response.ok) {
    throw new Error(`Backend returned HTTP ${response.status}`)
  }
  return (await response.json()) as T
}
