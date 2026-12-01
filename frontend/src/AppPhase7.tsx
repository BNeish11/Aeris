import { useEffect, useState } from 'react'
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query'
import { Activity, BarChart3, BellRing, ChevronLeft, ChevronRight, ClipboardList, Command, Gauge, LayoutDashboard, LogOut, Network, Plane, Settings, SlidersHorizontal } from 'lucide-react'
import { BrowserRouter, Navigate, NavLink, Outlet, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { changeEnvironment, getAgents, getAnalytics, getAudit, getDisruptions, getOperations, getOverview, getProgress, getRecovery, getSession, getSettings, login, logout, previewCommand, subscribeToEvents } from './api/dashboard'
import type { Environment } from './api/dashboard'
import { useUiStore } from './store/useUiStore'
import './App.css'

const queryClient = new QueryClient()
const navigation = [
  { path: '/overview', label: 'Overview', icon: LayoutDashboard },
  { path: '/operations', label: 'Operations', icon: Plane },
  { path: '/disruptions', label: 'Disruptions', icon: BellRing },
  { path: '/recovery', label: 'Recovery', icon: Gauge },
  { path: '/progress', label: 'Progress', icon: Activity },
  { path: '/scenario-lab', label: 'Scenario Lab', icon: SlidersHorizontal },
  { path: '/analytics', label: 'Analytics', icon: BarChart3 },
  { path: '/activity-audit', label: 'Activity & Audit', icon: ClipboardList },
  { path: '/settings', label: 'Settings', icon: Settings },
]

function App() {
  return <QueryClientProvider client={queryClient}><BrowserRouter><Routes><Route path="/sign-in" element={<SignIn />} /><Route element={<ProtectedLayout />}><Route element={<AppLayout />}><Route path="/overview" element={<Overview />} /><Route path="/operations" element={<Operations />} /><Route path="/disruptions" element={<Disruptions />} /><Route path="/recovery" element={<Recovery />} /><Route path="/progress" element={<Progress />} /><Route path="/scenario-lab" element={<ScenarioLab />} /><Route path="/analytics" element={<Analytics />} /><Route path="/activity-audit" element={<Audit />} /><Route path="/settings" element={<SettingsPage />} /></Route></Route><Route path="*" element={<Navigate to="/overview" replace />} /></Routes></BrowserRouter></QueryClientProvider>
}

function ProtectedLayout() {
  const session = useQuery({ queryKey: ['session'], queryFn: getSession, retry: false })
  if (session.isPending) return <StateMessage label="Checking backend session" />
  return session.data?.authenticated ? <Outlet /> : <Navigate to="/sign-in" replace />
}

function SignIn() {
  const navigate = useNavigate()
  const [error, setError] = useState('')
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    try { await login(String(form.get('username')), String(form.get('password'))); await queryClient.invalidateQueries({ queryKey: ['session'] }); navigate('/overview', { replace: true }) } catch { setError('Sign-in failed. Use the local COO demo account.') }
  }
  return <main className="auth-layout"><form className="auth-card" onSubmit={submit}><p className="eyebrow">AERIS / OPERATIONS CONTROL</p><h1>Sign in to the command center</h1><p className="muted">Local demo access only. Credentials remain server-side.</p><label>Username<input name="username" autoComplete="username" defaultValue="coo" /></label><label>Password<input name="password" type="password" autoComplete="current-password" defaultValue="aeris-demo" /></label>{error && <p className="form-error" role="alert">{error}</p>}<button className="primary-button" type="submit">Enter command center</button></form></main>
}

function AppLayout() {
  const collapsed = useUiStore((state) => state.sidebarCollapsed)
  const toggleSidebar = useUiStore((state) => state.toggleSidebar)
  const environment = useUiStore((state) => state.environment)
  const navigate = useNavigate()
  const location = useLocation()
  const current = navigation.find((item) => item.path === location.pathname)?.label ?? 'Overview'
  useEffect(() => {
    const source = subscribeToEvents(environment)
    const refresh = () => {
      void queryClient.invalidateQueries({ queryKey: ['overview', environment] })
      void queryClient.invalidateQueries({ queryKey: ['disruptions', environment] })
      void queryClient.invalidateQueries({ queryKey: ['agents', environment] })
    }
    source.addEventListener('operational', refresh)
    return () => { source.removeEventListener('operational', refresh); source.close() }
  }, [environment])
  async function signOut() { await logout(); queryClient.clear(); navigate('/sign-in', { replace: true }) }
  return <div className={`app-layout ${collapsed ? 'is-collapsed' : ''}`}><aside className="sidebar"><div className="brand"><Network size={20} aria-hidden="true" /><span>AERIS</span></div><nav aria-label="Primary navigation">{navigation.map(({ path, label, icon: Icon }) => <NavLink key={path} to={path} className={({ isActive }) => `nav-link ${isActive ? 'is-active' : ''}`}><Icon size={17} aria-hidden="true" /><span>{label}</span></NavLink>)}</nav><button className="collapse-button" onClick={toggleSidebar} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}>{collapsed ? <ChevronRight size={17} /> : <ChevronLeft size={17} />}<span>{collapsed ? 'Expand' : 'Collapse'}</span></button></aside><div className="main-column"><header className="topbar"><div><p className="breadcrumb">AERIS / {current.toUpperCase()}</p><h2>{current}</h2></div><div className="topbar-meta"><span className="connection"><span className="status-dot" />Backend session connected</span><span className="mode-badge">{environment.toUpperCase()} MODE</span><button className="icon-button" onClick={signOut} aria-label="Sign out"><LogOut size={17} /></button></div></header><main className="content"><Outlet /></main></div><CommandCenter /></div>
}

function CommandCenter() {
  const environment = useUiStore((state) => state.environment)
  const [open, setOpen] = useState(false)
  const [text, setText] = useState('')
  const [result, setResult] = useState<{ interpretation: string; intent_type: string; requires_confirmation: boolean } | null>(null)
  async function preview() { if (text.trim()) setResult(await previewCommand(environment, text)) }
  return <><button className="command-center" onClick={() => setOpen((value) => !value)} aria-expanded={open}><Command size={17} /><span>Command center</span></button>{open && <section className="command-drawer card"><div className="section-header"><h3>Command preview</h3><span>Read-only Phase 7 boundary</span></div><textarea value={text} onChange={(event) => setText(event.target.value)} placeholder="Ask for an operational assessment" rows={3} /><button className="primary-button" onClick={preview}>Preview intent</button>{result && <div className="preview-result"><b>{result.intent_type}</b><span>{result.interpretation}</span><span>{result.requires_confirmation ? 'Confirmation is deferred to Phase 8.' : 'No workflow was started.'}</span></div>}</section>}</>
}

function Overview() {
  const environment = useUiStore((state) => state.environment)
  const query = useQuery({ queryKey: ['overview', environment], queryFn: ({ signal }) => getOverview(environment, signal), refetchInterval: 60_000 })
  if (query.isPending) return <StateMessage label="Loading verified overview" />
  if (query.isError) return <ErrorState retry={query.refetch} />
  const health = query.data.health
  const healthStatus = typeof health?.status === 'string' ? health.status : 'No verified health score'
  const score = typeof health?.overall_score === 'number' ? health.overall_score : health?.overall_score ? Number(health.overall_score) : null
  const metrics = [['Flights', query.data.summary.flights], ['Disruptions', query.data.events.length], ['Crew', query.data.summary.crew], ['Passengers', query.data.summary.passenger_groups]]
  return <Page title="Overview" meta={query.data.meta}><section className="status-score card"><div><p className="metric-label">NETWORK STATUS SCORE</p><strong>{score === null ? '—' : score.toFixed(0)}</strong><span>/ 100</span></div><div className="score-message"><b>{healthStatus}</b><span>{health ? `Previous score: ${health.previous_score ?? '—'} · trend: ${health.trend ?? 'unknown'}` : 'Operational health will appear after a persisted score is available.'}<progress className="score-progress" max="100" value={score ?? 0} /></span></div><div><p className="metric-label">SNAPSHOT</p><b>{query.data.meta.snapshot_id ?? 'Unavailable'}</b><span className="muted">{query.data.meta.stale ? 'Stale or unavailable' : 'Persisted snapshot'}</span></div></section><div className="metric-grid">{metrics.map(([label, value]) => <section className="metric-card card" key={label}><p>{label}</p><strong>{value ?? '—'}</strong><span>Recorded in selected environment</span></section>)}</div><RecordList title="Active disruptions" rows={query.data.events} empty="No persisted disruption events." /><RecordList title="Recent updates" rows={query.data.updates} empty="No persisted audit updates." /><AgentSummary environment={environment} /></Page>
}

function AgentSummary({ environment }: { environment: Environment }) { const query = useQuery({ queryKey: ['agents', environment], queryFn: ({ signal }) => getAgents(environment, signal) }); if (query.isPending) return <section className="card table-card"><StateMessage label="Loading workflow telemetry" /></section>; return <RecordList title="Recorded AI workflow activity" rows={query.data?.workflows ?? []} empty="No workflow runs have been recorded." /> }

function Operations() { const environment = useUiStore((state) => state.environment); const [resource, setResource] = useState('flights'); const [search, setSearch] = useState(''); const query = useQuery({ queryKey: ['operations', environment, resource, search], queryFn: ({ signal }) => getOperations(resource, environment, search, signal) }); return <Page title="Operations"><div className="subtabs">{['flights', 'aircraft', 'crew', 'passengers', 'resources'].map((item) => <button className={resource === item ? 'tab is-selected' : 'tab'} key={item} onClick={() => setResource(item)}>{item}</button>)}</div><label className="filter-label">Search records<input value={search} onChange={(event) => setSearch(event.target.value)} /></label>{query.isPending ? <StateMessage label="Loading operational records" /> : query.isError ? <ErrorState retry={query.refetch} /> : <RecordList title={`${resource} · ${query.data.data.total} recorded`} rows={query.data.data.items} empty={`No ${resource} records in ${environment} mode.`} />}</Page> }
function Disruptions() { const environment = useUiStore((state) => state.environment); const query = useQuery({ queryKey: ['disruptions', environment], queryFn: ({ signal }) => getDisruptions(environment, signal), refetchInterval: 60_000 }); return <Page title="Disruptions">{query.isPending ? <StateMessage label="Loading disruption events" /> : query.isError ? <ErrorState retry={query.refetch} /> : <RecordList title="Evidence-linked events" rows={query.data.data.items} empty="No persisted disruption events." />}</Page> }
function Recovery() { const environment = useUiStore((state) => state.environment); const query = useQuery({ queryKey: ['recovery', environment], queryFn: ({ signal }) => getRecovery(environment, signal) }); return <Page title="Recovery"><p className="muted">Candidate ranking and compliance are backend-owned. Phase 8 actions remain unavailable.</p>{query.isPending ? <StateMessage label="Loading recovery plans" /> : query.isError ? <ErrorState retry={query.refetch} /> : <><RecordList title="Candidate plans" rows={query.data.plans} empty="No candidate plans have been persisted." /><div className="empty-state">Approval and execution controls are disabled until Phase 8 lifecycle validation exists.</div></>}</Page> }
function Progress() { const environment = useUiStore((state) => state.environment); const query = useQuery({ queryKey: ['progress', environment], queryFn: ({ signal }) => getProgress(environment, signal) }); return <Page title="Progress">{query.isPending ? <StateMessage label="Loading progress records" /> : query.isError ? <ErrorState retry={query.refetch} /> : <><RecordList title="Recorded execution tasks" rows={query.data.tasks} empty="No execution tasks have been recorded." /><RecordList title="Operational trend" rows={query.data.operational_trend} empty="No operational health trend is available." /></>}</Page> }
function ScenarioLab() { const environment = useUiStore((state) => state.environment); const setEnvironment = useUiStore((state) => state.setEnvironment); const aiExecutionMode = useUiStore((state) => state.aiExecutionMode); const setAiExecutionMode = useUiStore((state) => state.setAiExecutionMode); const [transitioning, setTransitioning] = useState(false); async function selectEnvironment(next: Environment) { setTransitioning(true); try { await changeEnvironment(next); queryClient.removeQueries({ predicate: (query) => query.queryKey[1] !== next }); setEnvironment(next) } finally { setTransitioning(false) } } return <Page title="Scenario Lab"><section className="card control-panel"><h3>Environment</h3><div className="segmented">{(['live', 'test'] as Environment[]).map((item) => <button disabled={transitioning} className={environment === item ? 'tab is-selected' : 'tab'} key={item} onClick={() => void selectEnvironment(item)}>{item.toUpperCase()}</button>)}</div><h3>AI execution</h3><div className="segmented">{(['offline', 'active'] as const).map((item) => <button className={aiExecutionMode === item ? 'tab is-selected' : 'tab'} key={item} onClick={() => setAiExecutionMode(item)}>{item.toUpperCase()}</button>)}</div><p className="muted">Mode selection is backend-validated and cache-scoped. AI execution remains independent; offline is default and dashboard reads make zero model calls.</p></section></Page> }
function Analytics() { const environment = useUiStore((state) => state.environment); const query = useQuery({ queryKey: ['analytics', environment], queryFn: ({ signal }) => getAnalytics(environment, signal) }); return <Page title="Analytics">{query.isPending ? <StateMessage label="Loading recorded analytics" /> : query.isError ? <ErrorState retry={query.refetch} /> : <><RecordList title="Snapshots" rows={query.data.snapshots} empty="No recorded snapshots." /><RecordList title="Operational health scores" rows={query.data.health_scores} empty="No recorded health scores." /></>}</Page> }
function Audit() { const environment = useUiStore((state) => state.environment); const query = useQuery({ queryKey: ['audit', environment], queryFn: ({ signal }) => getAudit(environment, signal) }); return <Page title="Activity & Audit">{query.isPending ? <StateMessage label="Loading audit records" /> : query.isError ? <ErrorState retry={query.refetch} /> : <RecordList title="Recorded audit events" rows={query.data.items} empty="No audit events have been recorded." />}</Page> }
function SettingsPage() { const environment = useUiStore((state) => state.environment); const query = useQuery({ queryKey: ['settings', environment], queryFn: ({ signal }) => getSettings(environment, signal) }); return <Page title="Settings">{query.isPending ? <StateMessage label="Loading validated settings" /> : query.isError ? <ErrorState retry={query.refetch} /> : <><RecordList title="Source health" rows={query.data.sources} empty="No source health records." /><RecordList title="Read-only safety rules" rows={query.data.rules} empty="No rule registry records." /></>}</Page> }

function Page({ title, meta, children }: { title: string; meta?: { stale: boolean; updated_at?: string | null }; children: React.ReactNode }) { return <div className="overview-page"><div className="page-heading"><div><p className="eyebrow">GLOBAL NETWORK / VERIFIED OPERATIONAL DATA</p><h1>{title}</h1></div><span className="timestamp">{meta?.stale ? 'Stale or unavailable' : meta?.updated_at ? `Updated ${new Date(meta.updated_at).toLocaleString()}` : 'Selected environment'}</span></div>{children}</div> }
function RecordList({ title, rows, empty }: { title: string; rows: Record<string, unknown>[]; empty: string }) { return <section className="card table-card"><SectionHeader title={title} meta={`${rows.length} records`} />{rows.length === 0 ? <div className="empty-state">{empty}</div> : <div className="record-list">{rows.slice(0, 100).map((row, index) => <details className="record" key={String(row.id ?? index)}><summary>{String(row.id ?? row.name ?? `Record ${index + 1}`)}<span>{String(row.status ?? row.outcome ?? row.severity ?? '')}</span></summary><dl>{Object.entries(row).slice(0, 10).map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{typeof value === 'object' ? JSON.stringify(value) : String(value ?? '—')}</dd></div>)}</dl></details>)}</div>}</section> }
function SectionHeader({ title, meta }: { title: string; meta: string }) { return <div className="section-header"><h3>{title}</h3><span>{meta}</span></div> }
function StateMessage({ label }: { label: string }) { return <div className="card empty-state" role="status">{label}</div> }
function ErrorState({ retry }: { retry: () => void }) { return <div className="card empty-state" role="alert">Unable to load persisted data.<button className="tab" onClick={retry}>Retry</button></div> }

export default App
