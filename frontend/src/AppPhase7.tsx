import { useEffect, useState } from 'react'
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query'
import { Activity, BarChart3, BellRing, ChevronLeft, ChevronRight, ClipboardList, Command, Gauge, LayoutDashboard, Network, Plane, Settings, SlidersHorizontal } from 'lucide-react'
import { BrowserRouter, Navigate, NavLink, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import { approveRecovery, changeEnvironment, confirmCommand, escalateRecovery, executeRecovery, getAgents, getAnalytics, getAudit, getDisruptions, getOperations, getOverview, getProgress, getRecovery, getSettings, getSystemHealth, modifyRecovery, previewCommand, rejectRecovery, requestAnalysis, resetScenario, runActiveAnalysis, sendRecoveryToDepartment, subscribeToAiActivity, subscribeToEvents } from './api/dashboard'
import type { AiActivityEntry, Environment } from './api/dashboard'
import { useUiStore } from './store/useUiStore'
import { formatDateTime, formatIdentifier, formatNumber, formatValue, humanizeKey } from './format'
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
  return <QueryClientProvider client={queryClient}><BrowserRouter><Routes><Route element={<AppLayout />}><Route path="/overview" element={<Overview />} /><Route path="/operations" element={<Operations />} /><Route path="/disruptions" element={<Disruptions />} /><Route path="/recovery" element={<Recovery />} /><Route path="/progress" element={<Progress />} /><Route path="/scenario-lab" element={<ScenarioLab />} /><Route path="/analytics" element={<Analytics />} /><Route path="/activity-audit" element={<Audit />} /><Route path="/settings" element={<SettingsPage />} /></Route><Route path="*" element={<Navigate to="/overview" replace />} /></Routes></BrowserRouter></QueryClientProvider>
}

function AppLayout() {
  const collapsed = useUiStore((state) => state.sidebarCollapsed)
  const toggleSidebar = useUiStore((state) => state.toggleSidebar)
  const environment = useUiStore((state) => state.environment)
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
  return <div className={`app-layout ${collapsed ? 'is-collapsed' : ''}`}><aside className="sidebar"><div className="brand"><Network size={20} aria-hidden="true" /><span>AERIS</span></div><nav aria-label="Primary navigation">{navigation.map(({ path, label, icon: Icon }) => <NavLink key={path} to={path} className={({ isActive }) => `nav-link ${isActive ? 'is-active' : ''}`}><Icon size={17} aria-hidden="true" /><span>{label}</span></NavLink>)}</nav><button className="collapse-button" onClick={toggleSidebar} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}>{collapsed ? <ChevronRight size={17} /> : <ChevronLeft size={17} />}<span>{collapsed ? 'Expand' : 'Collapse'}</span></button></aside><div className="main-column"><header className="topbar"><div><p className="breadcrumb">AERIS / {current.toUpperCase()}</p><h2>{current}</h2></div><div className="topbar-meta"><span className="connection"><span className="status-dot" />Local services connected</span><span className="mode-badge">{environment.toUpperCase()} MODE</span></div></header><main className="content"><Outlet /></main></div><CommandCenter /></div>
}

function CommandCenter() {
  const environment = useUiStore((state) => state.environment)
  const [open, setOpen] = useState(false)
  const [text, setText] = useState('')
  const [targetId, setTargetId] = useState('')
  const [version, setVersion] = useState('1')
  const [message, setMessage] = useState('')
  const [result, setResult] = useState<{ interpretation: string; intent_type: string; requires_confirmation: boolean } | null>(null)
  async function preview() { if (text.trim()) { setMessage(''); setResult(await previewCommand(environment, text, targetId || undefined)) } }
  async function confirm() { if (!result?.requires_confirmation || !targetId.trim()) return; try { const response = await confirmCommand({ environment, text, target_id: targetId, expected_version: Number(version) || 1, idempotency_key: `command-${Date.now()}`, reason: 'Confirmed in Command Center.' }); setMessage(String(response.confirmed ? 'Confirmed and recorded by the backend.' : 'Confirmation was not applied.')) } catch (error) { setMessage(error instanceof Error ? error.message : 'Confirmation failed; refresh and retry.') } }
  return <><button className="command-center" onClick={() => setOpen((value) => !value)} aria-expanded={open}><Command size={17} /><span>Command center</span></button>{open && <section className="command-drawer card"><div className="section-header"><h3>Command preview</h3><span>Backend confirmation required</span></div><textarea value={text} onChange={(event) => setText(event.target.value)} placeholder="Ask for an operational assessment" rows={3} /><label className="filter-label">Target recommendation<input value={targetId} onChange={(event) => setTargetId(event.target.value)} placeholder="Recommendation ID" /></label><label className="filter-label">Current version<input value={version} onChange={(event) => setVersion(event.target.value)} inputMode="numeric" /></label><button className="primary-button" onClick={preview}>Preview intent</button>{result && <div className="preview-result"><b>{result.intent_type}</b><span>{result.interpretation}</span>{result.requires_confirmation ? <button className="primary-button" disabled={!targetId.trim()} onClick={() => void confirm()}>Confirm backend action</button> : <span>No workflow was started.</span>}{message && <span role="status">{message}</span>}</div>}</section>}</>
}

function Overview() {
  const environment = useUiStore((state) => state.environment)
  const query = useQuery({ queryKey: ['overview', environment], queryFn: ({ signal }) => getOverview(environment, signal), refetchInterval: 15_000 })
  if (query.isPending) return <StateMessage label="Loading verified overview" />
  if (query.isError) return <ErrorState retry={query.refetch} />
  const health = query.data.health
  const healthStatus = typeof health?.status === 'string' ? health.status : 'No verified health score'
  const score = typeof health?.overall_score === 'number' ? health.overall_score : health?.overall_score ? Number(health.overall_score) : null
  const metrics = [['Flights', query.data.summary.flights], ['Disruptions', query.data.events.length], ['Crew', query.data.summary.crew], ['Passengers', query.data.summary.passenger_groups]]
  return <Page title="Overview" meta={query.data.meta}><section className="status-score card"><div><p className="metric-label">NETWORK STATUS SCORE</p><strong>{score === null ? '—' : score.toFixed(0)}</strong><span>/ 100</span></div><div className="score-message"><b>{healthStatus}</b><span>{health ? `Previous score: ${formatValue('previous_score', health.previous_score)} · trend: ${formatValue('status', health.trend ?? 'unknown')}` : 'Operational health will appear after a persisted score is available.'}<progress className="score-progress" max="100" value={score ?? 0} /></span></div><div><p className="metric-label">SNAPSHOT</p><b title={query.data.meta.snapshot_id ?? undefined}>{query.data.meta.snapshot_id ? formatIdentifier(query.data.meta.snapshot_id) : 'Unavailable'}</b><span className="muted">{query.data.meta.stale ? 'Stale or unavailable' : 'Persisted snapshot'}</span></div></section><div className="metric-grid">{metrics.map(([label, value]) => <section className="metric-card card" key={label}><p>{label}</p><strong>{formatValue(String(label), value)}</strong><span>Recorded in selected environment</span></section>)}</div><RecordList title="Active disruptions" rows={query.data.events} empty="No persisted disruption events." /><RecordList title="Recent updates" rows={query.data.updates} empty="No persisted audit updates." />    <LiveAiActivity key={environment} environment={environment} events={query.data.events} /><AgentSummary environment={environment} /></Page>}
function AgentSummary({ environment }: { environment: Environment }) { const query = useQuery({ queryKey: ['agents', environment], queryFn: ({ signal }) => getAgents(environment, signal), refetchInterval: 15_000 }); if (query.isPending) return <section className="card table-card"><StateMessage label="Loading agent readiness" /></section>; if (query.isError) return <ErrorState retry={query.refetch} />; return <><RecordList title="Available agents" rows={query.data.configured_agents ?? []} empty="No configured agents are available." /><RecordList title="Recorded AI workflow activity" rows={query.data.workflows ?? []} empty="No workflow runs have been recorded. Agents are ready; offline execution starts only from a bounded analysis request." /></> }

const AI_STEP_LABELS: Record<AiActivityEntry['type'], string> = {
  workflow_started: 'Workflow started',
  tool_completed: 'Read-only facts gathered',
  agent_started: 'Agent started',
  agent_completed: 'Agent finished',
  agent_failed: 'Agent failed',
  workflow_completed: 'Workflow completed',
  workflow_failed: 'Workflow failed',
}

function describeAiStep(entry: AiActivityEntry): string {
  const parts: string[] = []
  if (entry.role) parts.push(humanizeKey(entry.role))
  if (entry.model) parts.push(entry.model)
  if (entry.tool_name) parts.push(humanizeKey(entry.tool_name))
  if (entry.call_count !== undefined && entry.max_calls !== undefined) parts.push(`${entry.call_count} of ${entry.max_calls} model calls used`)
  if (entry.input_tokens != null || entry.output_tokens != null) parts.push(`${formatNumber(entry.input_tokens ?? 0)} input / ${formatNumber(entry.output_tokens ?? 0)} output tokens`)
  if (entry.eligible_count !== undefined) parts.push(`${formatNumber(entry.eligible_count)} eligible candidates`)
  if (entry.error) parts.push(`Error: ${humanizeKey(entry.error)}`)
  return parts.join(' · ')
}

function LiveAiActivity({ environment, events }: { environment: Environment; events: Record<string, unknown>[] }) {
  const [entries, setEntries] = useState<AiActivityEntry[]>([])
  const [approved, setApproved] = useState(false)
  const [running, setRunning] = useState(false)
  const [runMessage, setRunMessage] = useState('')
  const eventId = typeof events[0]?.id === 'string' ? events[0].id : ''

  useEffect(() => {
    const source = subscribeToAiActivity(environment)
    source.addEventListener('activity', (message: Event) => {
      const entry = JSON.parse((message as MessageEvent<string>).data) as AiActivityEntry
      setEntries((current) => [...current.filter((item) => item.seq !== entry.seq), entry].slice(-100))
    })
    return () => source.close()
  }, [environment])

  async function runAnalysis() {
    setRunning(true)
    setRunMessage('')
    try {
      const result = await runActiveAnalysis(environment, eventId)
      setRunMessage(`Run finished: ${result.eligible_candidate_ids.length} eligible candidates. Recommendations stay simulated and require approval.`)
      await Promise.all(['agents', 'overview', 'recovery'].map((key) => queryClient.invalidateQueries({ queryKey: [key, environment] })))
    } catch (error) {
      setRunMessage(error instanceof Error && error.message.includes('ai_execution_mode_offline') ? 'AI is offline on the backend, so no model calls were made. Set AI_EXECUTION_MODE=active in .env, restart the backend, then run again.' : error instanceof Error ? error.message : 'Active AI run failed.')
    } finally {
      setRunning(false)
    }
  }

  return <section className="card table-card"><h3>Live AI activity</h3><p className="muted">Shows step metadata only: which role ran, which model, call counts, and tokens. Nothing runs on page load; a run starts only when you approve and click below.</p><label className="muted"><input type="checkbox" checked={approved} onChange={(event) => setApproved(event.target.checked)} /> Approve bounded model calls (maximum 15, no automatic retries, billable API usage)</label><div className="segmented"><button className="tab" disabled={!approved || running || !eventId} onClick={() => void runAnalysis()}>{running ? 'Running analysis…' : 'Run active AI analysis'}</button></div>{runMessage && <p className="muted" role="status">{runMessage}</p>}{entries.length === 0 ? <p className="muted">No live AI activity yet in this session.</p> : <ol>{[...entries].reverse().map((entry) => <li key={entry.seq}><strong>{AI_STEP_LABELS[entry.type]}</strong> <span className="muted">{formatDateTime(entry.timestamp)}</span><div>{describeAiStep(entry)}</div></li>)}</ol>}</section>
}

function Operations() { const environment = useUiStore((state) => state.environment); const [resource, setResource] = useState('flights'); const [search, setSearch] = useState(''); const query = useQuery({ queryKey: ['operations', environment, resource, search], queryFn: ({ signal }) => getOperations(resource, environment, search, signal) }); return <Page title="Operations"><div className="subtabs">{['flights', 'aircraft', 'crew', 'passengers', 'resources'].map((item) => <button className={resource === item ? 'tab is-selected' : 'tab'} key={item} onClick={() => setResource(item)}>{item}</button>)}</div><label className="filter-label">Search records<input value={search} onChange={(event) => setSearch(event.target.value)} /></label>{query.isPending ? <StateMessage label="Loading operational records" /> : query.isError ? <ErrorState retry={query.refetch} /> : <RecordList title={`${resource} · ${query.data.data.total} recorded`} rows={query.data.data.items} empty={`No ${resource} records in ${environment} mode.`} />}</Page> }function Disruptions() { const environment = useUiStore((state) => state.environment); const query = useQuery({ queryKey: ['disruptions', environment], queryFn: ({ signal }) => getDisruptions(environment, signal), refetchInterval: 60_000 }); return <Page title="Disruptions">{query.isPending ? <StateMessage label="Loading disruption events" /> : query.isError ? <ErrorState retry={query.refetch} /> : <RecordList title="Evidence-linked events" rows={query.data.data.items} empty="No persisted disruption events." />}</Page> }
function Recovery() { const environment = useUiStore((state) => state.environment); const query = useQuery({ queryKey: ['recovery', environment], queryFn: ({ signal }) => getRecovery(environment, signal) }); async function refresh() { await Promise.all(['recovery', 'progress', 'overview', 'audit'].map((key) => queryClient.invalidateQueries({ queryKey: [key, environment] }))) } return <Page title="Recovery"><p className="muted">Every consequential action is revalidated by the backend and remains simulated.</p>{query.isPending ? <StateMessage label="Loading recovery plans" /> : query.isError ? <ErrorState retry={query.refetch} /> : <><RecordList title="Candidate plans" rows={query.data.plans} empty="No candidate plans have been persisted." />{query.data.plans.map((plan) => { const recommendation = query.data.recommendations.find((item) => item.candidate_plan_id === plan.id); return <RecoveryActions key={String(plan.id)} environment={environment} plan={plan} recommendation={recommendation} onComplete={refresh} /> })}</>}</Page> }

function RecoveryActions({ environment, plan, recommendation, onComplete }: { environment: Environment; plan: Record<string, unknown>; recommendation?: Record<string, unknown>; onComplete: () => Promise<void> }) { const [reason, setReason] = useState('Decision recorded for simulated recovery.'); const [pending, setPending] = useState(false); const [error, setError] = useState(''); const status = String(recommendation?.status ?? 'not_requested'); const outcome = String(plan.status ?? 'unknown'); const blocked = outcome !== 'eligible' || String((plan.details as Record<string, unknown> | undefined)?.compliance_outcome ?? 'Pass') !== 'Pass'; const id = String(recommendation?.id ?? ''); const version = Number(recommendation?.version ?? 1); async function act(action: () => Promise<unknown>) { setPending(true); setError(''); try { await action(); await onComplete() } catch (actionError) { setError(actionError instanceof Error ? actionError.message : 'Action failed; refresh and retry.') } finally { setPending(false) } } const key = () => `${id}-${Date.now()}-${Math.random().toString(16).slice(2)}`; return <section className="card table-card"><SectionHeader title={`Plan ${String(plan.id)}`} meta={`${humanizeKey(outcome)} · ${humanizeKey(status)}`} />{recommendation ? <><p className="muted">Recommendation version {version}. Compliance is independently rechecked before approval and execution.</p><label className="filter-label">Decision rationale<textarea value={reason} onChange={(event) => setReason(event.target.value)} rows={2} /></label><div className="subtabs"><button className="tab" disabled={pending || blocked || status !== 'pending'} onClick={() => void act(() => approveRecovery(id, { environment, expected_version: version, idempotency_key: key(), reason }))}>Approve</button><button className="tab" disabled={pending || status !== 'pending'} onClick={() => void act(() => rejectRecovery(id, { environment, expected_version: version, idempotency_key: key(), reason }))}>Reject</button><button className="tab" disabled={pending || status === 'completed'} onClick={() => void act(() => escalateRecovery(id, { environment, expected_version: version, idempotency_key: key(), reason }))}>Escalate</button><button className="tab" disabled={pending || status !== 'approved'} onClick={() => void act(() => executeRecovery(id, { environment, expected_version: version, idempotency_key: key(), reason }))}>Execute simulation</button><button className="tab" disabled={pending || status !== 'approved'} onClick={() => void act(() => sendRecoveryToDepartment(id, { environment, expected_version: version, idempotency_key: key(), reason, department: 'network-operations' }))}>Send to department</button><button className="tab" disabled={pending || status === 'approved' || status === 'completed'} onClick={() => void act(() => modifyRecovery(id, { environment, expected_version: version, idempotency_key: key(), reason, details: {} }))}>Modify</button></div></> : <button className="tab" disabled={pending || blocked} onClick={() => void act(() => requestAnalysis(environment, String(plan.id), reason))}>Request analysis</button>}{blocked && <p className="form-error">Approval disabled: compliance is blocked or unresolved.</p>}{error && <p className="form-error" role="alert">{error}</p>}</section> }
function Progress() { const environment = useUiStore((state) => state.environment); const query = useQuery({ queryKey: ['progress', environment], queryFn: ({ signal }) => getProgress(environment, signal) }); return <Page title="Progress">{query.isPending ? <StateMessage label="Loading progress records" /> : query.isError ? <ErrorState retry={query.refetch} /> : <><RecordList title="Recorded execution tasks" rows={query.data.tasks} empty="No execution tasks have been recorded." /><RecordList title="Operational trend" rows={query.data.operational_trend} empty="No operational health trend is available." /></>}</Page> }
type CrisisScenarioKey = 'weather_ground_stop' | 'aircraft_out_of_service' | 'crew_legality_risk' | 'destination_airport_closure' | 'hotel_seat_shortfall'
const CRISIS_SCENARIOS: { key: CrisisScenarioKey; label: string }[] = [
  { key: 'weather_ground_stop', label: 'Severe weather ground stop at MCI' },
  { key: 'aircraft_out_of_service', label: 'Aircraft removed from service' },
  { key: 'crew_legality_risk', label: 'Crew duty-limit risk' },
  { key: 'destination_airport_closure', label: 'Destination airport closure' },
  { key: 'hotel_seat_shortfall', label: 'Hotel and seat shortfall' },
]

function ScenarioLab() { const environment = useUiStore((state) => state.environment); const setEnvironment = useUiStore((state) => state.setEnvironment); const healthQuery = useQuery({ queryKey: ['system-health'], queryFn: ({ signal }) => getSystemHealth(signal), refetchInterval: 30_000 }); const aiExecutionMode = healthQuery.data?.ai_execution_mode; const [transitioning, setTransitioning] = useState(false); const [resetMessage, setResetMessage] = useState(''); const [crisisScenario, setCrisisScenario] = useState<CrisisScenarioKey>('weather_ground_stop'); const query = useQuery({ queryKey: ['recovery', environment], queryFn: ({ signal }) => getRecovery(environment, signal) }); async function selectEnvironment(next: Environment) { setTransitioning(true); setResetMessage(''); try { await changeEnvironment(next); queryClient.removeQueries({ predicate: (query) => query.queryKey[1] !== next }); setEnvironment(next) } catch (error) { setResetMessage(error instanceof Error ? error.message : `${next.toUpperCase()} mode is unavailable.`) } finally { setTransitioning(false) } } async function resetTest() { setTransitioning(true); setResetMessage(''); try { const result = await resetScenario(undefined, crisisScenario); setResetMessage(`Test reset to ${CRISIS_SCENARIOS.find((item) => item.key === crisisScenario)?.label ?? crisisScenario} (${result.snapshot_id}); audit history retained.`); await queryClient.invalidateQueries() } catch (error) { setResetMessage(error instanceof Error ? error.message : 'Test reset failed.') } finally { setTransitioning(false) } } return <Page title="Scenario Lab"><section className="card control-panel"><h3>Environment</h3><div className="segmented">{(['live', 'test'] as Environment[]).map((item) => <button disabled={transitioning} className={environment === item ? 'tab is-selected' : 'tab'} key={item} onClick={() => void selectEnvironment(item)}>{item.toUpperCase()}</button>)}</div><h3>AI execution</h3><p className="muted" role="status">{healthQuery.isError ? 'Backend AI mode unavailable; check the backend connection.' : aiExecutionMode ? `Backend mode: ${aiExecutionMode.toUpperCase()}.` : 'Checking backend AI mode…'} Read-only. To change it, set AI_EXECUTION_MODE in .env and restart the backend.</p><label className="muted">Crisis scenario <select value={crisisScenario} disabled={transitioning || environment !== 'test'} onChange={(event) => setCrisisScenario(event.target.value as CrisisScenarioKey)}>{CRISIS_SCENARIOS.map((item) => <option key={item.key} value={item.key}>{item.label}</option>)}</select></label><button className="tab" disabled={transitioning || environment !== 'test'} onClick={() => void resetTest()}>Reset test scenario</button>{resetMessage && <p className="muted" role="status">{resetMessage}</p>}<p className="muted">Dashboard reads make zero model calls in either mode.</p></section>{query.isPending ? <StateMessage label="Loading available scenarios" /> : query.isError ? <ErrorState retry={query.refetch} /> : <RecordList title={`${environment.toUpperCase()} scenarios`} rows={query.data.plans} empty={`No scenarios are available in ${environment} mode.`} />}</Page> }
function Analytics() { const environment = useUiStore((state) => state.environment); const query = useQuery({ queryKey: ['analytics', environment], queryFn: ({ signal }) => getAnalytics(environment, signal) }); return <Page title="Analytics">{query.isPending ? <StateMessage label="Loading recorded analytics" /> : query.isError ? <ErrorState retry={query.refetch} /> : <><RecordList title="Snapshots" rows={query.data.snapshots} empty="No recorded snapshots." /><RecordList title="Operational health scores" rows={query.data.health_scores} empty="No recorded health scores." /></>}</Page> }
function Audit() { const environment = useUiStore((state) => state.environment); const query = useQuery({ queryKey: ['audit', environment], queryFn: ({ signal }) => getAudit(environment, signal) }); return <Page title="Activity & Audit">{query.isPending ? <StateMessage label="Loading audit records" /> : query.isError ? <ErrorState retry={query.refetch} /> : <RecordList title="Recorded audit events" rows={query.data.items} empty="No audit events have been recorded." />}</Page> }
function SettingsPage() { const environment = useUiStore((state) => state.environment); const query = useQuery({ queryKey: ['settings', environment], queryFn: ({ signal }) => getSettings(environment, signal) }); return <Page title="Settings">{query.isPending ? <StateMessage label="Loading validated settings" /> : query.isError ? <ErrorState retry={query.refetch} /> : <><RecordList title="Source health" rows={query.data.sources} empty="No source health records." /><RecordList title="Read-only safety rules" rows={query.data.rules} empty="No rule registry records." /></>}</Page> }

function Page({ title, meta, children }: { title: string; meta?: { stale: boolean; updated_at?: string | null }; children: React.ReactNode }) { return <div className="overview-page"><div className="page-heading"><div><p className="eyebrow">GLOBAL NETWORK / VERIFIED OPERATIONAL DATA</p><h1>{title}</h1></div><span className="timestamp">{meta?.stale ? 'Stale or unavailable' : meta?.updated_at ? `Updated ${formatDateTime(meta.updated_at)}` : 'Selected environment'}</span></div>{children}</div> }
function RecordList({ title, rows, empty }: { title: string; rows: Record<string, unknown>[]; empty: string }) { return <section className="card table-card"><SectionHeader title={title} meta={`${rows.length} records`} />{rows.length === 0 ? <div className="empty-state">{empty}</div> : <div className="record-list">{rows.slice(0, 100).map((row, index) => <details className="record" key={String(row.id ?? index)}><summary>{row.name ? String(row.name) : row.id ? formatIdentifier(String(row.id)) : `Record ${index + 1}`}<span>{formatValue('status', row.status ?? row.outcome ?? row.severity ?? '')}</span></summary><dl>{Object.entries(row).slice(0, 10).map(([key, value]) => <div key={key}><dt>{humanizeKey(key)}</dt><dd>{formatValue(key, value)}</dd></div>)}</dl></details>)}</div>}</section> }
function SectionHeader({ title, meta }: { title: string; meta: string }) { return <div className="section-header"><h3>{title}</h3><span>{meta}</span></div> }
function StateMessage({ label }: { label: string }) { return <div className="card empty-state" role="status">{label}</div> }
function ErrorState({ retry }: { retry: () => void }) { return <div className="card empty-state" role="alert">Unable to load persisted data.<button className="tab" onClick={retry}>Retry</button></div> }

export default App
