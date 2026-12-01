import { useEffect, useState } from 'react'
import './App.css'

type HealthResponse = {
  service: string
  version: string
  status: string
  phase: string
  ai_execution_mode: string
  timestamp: string
}

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()

    fetch(`${apiBaseUrl}/api/v1/system/health`, { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) {
          throw new Error(`Backend returned HTTP ${response.status}`)
        }
        return (await response.json()) as HealthResponse
      })
      .then((response) => {
        setHealth(response)
        setError(null)
      })
      .catch((requestError: unknown) => {
        if (requestError instanceof DOMException && requestError.name === 'AbortError') {
          return
        }
        setError('Backend unavailable. Start the FastAPI service on port 8000.')
      })
      .finally(() => setIsLoading(false))

    return () => controller.abort()
  }, [])

  return (
    <main className="shell">
      <header className="masthead">
        <div>
          <p className="eyebrow">AERIS / OPERATIONS CONTROL</p>
          <h1>Bootstrap environment</h1>
        </div>
        <span className="mode-label">OFFLINE AI</span>
      </header>

      <section className="status-panel" aria-labelledby="status-heading">
        <div className="panel-heading">
          <div>
            <p className="eyebrow">SYSTEM CHECK</p>
            <h2 id="status-heading">Local services</h2>
          </div>
          <span className={`status-dot ${health ? 'is-ready' : ''}`} aria-hidden="true" />
        </div>

        {isLoading && <p className="status-message">Checking backend connection...</p>}
        {error && <p className="status-message is-error">{error}</p>}
        {health && (
          <dl className="health-grid">
            <div>
              <dt>API status</dt>
              <dd>{health.status.toUpperCase()}</dd>
            </div>
            <div>
              <dt>Bootstrap phase</dt>
              <dd>{health.phase}</dd>
            </div>
            <div>
              <dt>API version</dt>
              <dd>{health.version}</dd>
            </div>
            <div>
              <dt>Last checked</dt>
              <dd>{new Date(health.timestamp).toLocaleTimeString()}</dd>
            </div>
          </dl>
        )}
      </section>

      <footer>
        <span>Phase 0 bootstrap only</span>
        <span>Backend: {apiBaseUrl}</span>
      </footer>
    </main>
  )
}

export default App