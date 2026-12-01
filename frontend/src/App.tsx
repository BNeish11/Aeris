import { useState } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  Activity,
  BarChart3,
  BellRing,
  BookOpenCheck,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Command,
  Gauge,
  LayoutDashboard,
  LogOut,
  Network,
  Plane,
  Settings,
  SlidersHorizontal,
} from 'lucide-react'
import { BrowserRouter, Navigate, NavLink, Outlet, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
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

const pageCopy: Record<string, { title: string; description: string }> = {
  Operations: { title: 'Operations', description: 'Operational records will be connected in Phase 7.' },
  Disruptions: { title: 'Disruptions', description: 'Event monitoring and investigation will be connected in Phase 7.' },
  Recovery: { title: 'Recovery', description: 'Validated recovery comparisons will be connected in Phase 7.' },
  Progress: { title: 'Progress', description: 'Restoration progress will be connected in Phase 7.' },
  'Scenario Lab': { title: 'Scenario Lab', description: 'Test controls and the mode selector arrive in Phase 7.' },
  Analytics: { title: 'Analytics', description: 'Historical operational analytics will be connected in Phase 7.' },
  'Activity & Audit': { title: 'Activity & Audit', description: 'Traceable audit records will be connected in Phase 7.' },
  Settings: { title: 'Settings', description: 'Approved configuration controls will be connected in Phase 7.' },
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/sign-in" element={<SignIn />} />
          <Route element={<ProtectedLayout />}>
            <Route element={<AppLayout />}>
              <Route path="/overview" element={<Overview />} />
              {navigation.slice(1).map((item) => (
                <Route key={item.path} path={item.path} element={<FoundationPage label={item.label} />} />
              ))}
            </Route>
          </Route>
          <Route path="*" element={<Navigate to="/overview" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  )
}

function ProtectedLayout() {
  const authenticated = window.localStorage.getItem('aeris-demo-session') === 'coo'
  return authenticated ? <Outlet /> : <Navigate to="/sign-in" replace />
}

function SignIn() {
  const navigate = useNavigate()
  const [error, setError] = useState('')

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    if (form.get('username') === 'coo' && form.get('password') === 'aeris-demo') {
      window.localStorage.setItem('aeris-demo-session', 'coo')
      navigate('/overview', { replace: true })
      return
    }
    setError('Use the local demo account: coo / aeris-demo')
  }

  return (
    <main className="auth-layout">
      <form className="auth-card" onSubmit={submit}>
        <p className="eyebrow">AERIS / OPERATIONS CONTROL</p>
        <h1>Sign in to the command center</h1>
        <p className="muted">Local demo access only. No production identity integration is enabled.</p>
        <label>Username<input name="username" autoComplete="username" defaultValue="coo" /></label>
        <label>Password<input name="password" type="password" autoComplete="current-password" defaultValue="aeris-demo" /></label>
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="primary-button" type="submit">Enter command center</button>
      </form>
    </main>
  )
}

function AppLayout() {
  const collapsed = useUiStore((state) => state.sidebarCollapsed)
  const toggleSidebar = useUiStore((state) => state.toggleSidebar)
  const navigate = useNavigate()
  const location = useLocation()
  const current = navigation.find((item) => item.path === location.pathname)?.label ?? 'Overview'

  function signOut() {
    window.localStorage.removeItem('aeris-demo-session')
    navigate('/sign-in', { replace: true })
  }

  return (
    <div className={`app-layout ${collapsed ? 'is-collapsed' : ''}`}>
      <aside className="sidebar">
        <div className="brand"><Network size={20} aria-hidden="true" /><span>AERIS</span></div>
        <nav aria-label="Primary navigation">
          {navigation.map(({ path, label, icon: Icon }) => (
            <NavLink key={path} to={path} className={({ isActive }) => `nav-link ${isActive ? 'is-active' : ''}`}>
              <Icon size={17} aria-hidden="true" /><span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <button className="collapse-button" onClick={toggleSidebar} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}>
          {collapsed ? <ChevronRight size={17} /> : <ChevronLeft size={17} />}
          <span>{collapsed ? 'Expand' : 'Collapse'}</span>
        </button>
      </aside>
      <div className="main-column">
        <header className="topbar">
          <div><p className="breadcrumb">AERIS / {current.toUpperCase()}</p><h2>{current}</h2></div>
          <div className="topbar-meta"><span className="connection"><span className="status-dot" />Local services connected</span><span className="mode-badge">TEST MODE</span><button className="icon-button" onClick={signOut} aria-label="Sign out"><LogOut size={17} /></button></div>
        </header>
        <main className="content"><Outlet /></main>
      </div>
      <button className="command-center" aria-label="Open command center"><Command size={17} /><span>Command center</span></button>
    </div>
  )
}

function Overview() {
  return (
    <div className="overview-page">
      <div className="page-heading"><div><p className="eyebrow">GLOBAL NETWORK / LIVE OPERATIONAL PICTURE</p><h1>Overview</h1></div><span className="timestamp">Evaluated locally · offline rehearsal</span></div>
      <section className="status-score card">
        <div><p className="metric-label">NETWORK STATUS SCORE</p><strong>—</strong><span>/ 100</span></div>
        <div className="score-message"><b>Awaiting verified operational data</b><span>Connect Phase 7 API contracts before showing live scores.</span><div className="score-track"><i /></div></div>
        <div><p className="metric-label">CLASSIFICATION</p><b>Foundation ready</b><span>No operational claim</span></div>
      </section>
      <div className="metric-grid">
        {['Flights', 'Disruptions', 'Crew Availability', 'Passenger Risk'].map((label) => <section className="metric-card card" key={label}><p>{label}</p><strong>—</strong><span>Not connected in Phase 6</span></section>)}
      </div>
      <section className="card table-card"><SectionHeader title="Active Disruptions" meta="Foundation placeholder" /><div className="empty-state"><BellRing size={18} /><span>Verified disruption events will appear here after the Phase 7 API integration.</span></div></section>
      <section className="card table-card"><SectionHeader title="Recent Updates" meta="All times UTC" /><div className="empty-state"><ClipboardList size={18} /><span>Audit-linked updates are intentionally unavailable in the frontend foundation.</span></div></section>
      <section className="card workflow-card"><SectionHeader title="AI Workflow" meta="Human approval required for operational actions" /><div className="workflow-grid"><WorkflowNode title="Orchestrator" detail="Offline controller boundary" /><WorkflowNode title="Specialist agents" detail="Read-only workflow boundary" /><WorkflowNode title="Deterministic services" detail="Compliance and scoring boundary" /></div></section>
    </div>
  )
}

function SectionHeader({ title, meta }: { title: string; meta: string }) {
  return <div className="section-header"><h3>{title}</h3><span>{meta}</span></div>
}

function WorkflowNode({ title, detail }: { title: string; detail: string }) {
  return <div className="workflow-node"><b>{title}</b><span>{detail}</span></div>
}

function FoundationPage({ label }: { label: string }) {
  const copy = pageCopy[label]
  return <section className="foundation-page card"><p className="eyebrow">PHASE 6 FOUNDATION</p><h1>{copy.title}</h1><p className="muted">{copy.description}</p><div className="empty-state"><BookOpenCheck size={18} /><span>Navigation and layout are ready. No placeholder operational records are rendered.</span></div></section>
}

export default App
