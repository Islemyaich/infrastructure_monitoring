import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  fetchActiveAlerts,
  fetchAlertHistory,
  fetchContainers,
  fetchContainerLogs,
  fetchHealth,
  fetchMetrics,
  manageContainer,
} from './api'
import AnalyticsView from './AnalyticsView'
import './App.css'

const POLL_INTERVAL = 15_000

function Icon({ name, size = 18 }) {
  const paths = {
    overview: <><rect x="3" y="3" width="7" height="7" rx="1" /><rect x="14" y="3" width="7" height="5" rx="1" /><rect x="14" y="12" width="7" height="9" rx="1" /><rect x="3" y="14" width="7" height="7" rx="1" /></>,
    containers: <><rect x="3" y="5" width="18" height="15" rx="2" /><path d="M8 5V3h8v2M3 10h18M8 10v3m8-3v3" /></>,
    alerts: <><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9" /><path d="M10 21h4" /></>,
    refresh: <><path d="M20 7v5h-5M4 17v-5h5" /><path d="M5.6 9A7 7 0 0 1 18 6l2 2M4 16l2 2a7 7 0 0 0 12.4-3" /></>,
    arrow: <><path d="M7 17 17 7M7 7h10v10" /></>,
    cpu: <><rect x="6" y="6" width="12" height="12" rx="2" /><path d="M9 9h6v6H9zM9 2v4m6-4v4M9 18v4m6-4v4M2 9h4m-4 6h4m12-6h4m-4 6h4" /></>,
    memory: <><rect x="3" y="5" width="18" height="14" rx="2" /><path d="M7 9h2v6H7zm4 0h2v6h-2zm4 0h2v6h-2zM7 2v3m5-3v3m5-3v3M7 19v3m5-3v3m5-3v3" /></>,
    analytics: <><path d="M3 3v18h18" /><path d="m7 14 4-4 4 3 6-7" /></>,
    clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
    check: <path d="m5 12 4 4L19 6" />,
    close: <path d="m18 6-12 12M6 6l12 12" />,
  }
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name] || paths.overview}</svg>
}

function formatBytes(bytes) {
  if (bytes == null || !Number.isFinite(Number(bytes))) return '—'
  const value = Number(bytes)
  if (value < 1024) return `${value} B`
  const units = ['KB', 'MB', 'GB', 'TB']
  let scaled = value / 1024
  let index = 0
  while (scaled >= 1024 && index < units.length - 1) { scaled /= 1024; index += 1 }
  return `${scaled.toFixed(1)} ${units[index]}`
}

function formatTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }).format(date)
}

function StatusBadge({ status }) {
  const normalized = String(status || 'unknown').toLowerCase()
  return <span className={`status-badge ${normalized === 'running' ? 'status-running' : 'status-stopped'}`}><span className="status-dot" />{normalized}</span>
}

function DependencyBadge({ name, status }) {
  return <span className={`dependency-badge dependency-${status || 'unknown'}`} title={`${name}: ${status || 'unknown'}`}><span className="dependency-dot" />{name}</span>
}

function MetricBar({ label, value, tone = 'blue' }) {
  const available = value !== null && value !== undefined && Number.isFinite(Number(value))
  const percent = available ? Math.max(0, Math.min(100, Number(value))) : 0
  return <div className="metric-bar-block"><div className="metric-bar-label"><span>{label}</span><strong>{available ? `${Number(value).toFixed(1)}%` : '—'}</strong></div><div className="metric-track"><span className={`metric-fill fill-${tone}`} style={{ width: `${percent}%` }} /></div></div>
}

function EmptyState({ title, detail }) {
  return <div className="empty-state"><span className="empty-mark"><Icon name="check" size={22} /></span><strong>{title}</strong><p>{detail}</p></div>
}

function App() {
  const [view, setView] = useState('overview')
  const [containers, setContainers] = useState([])
  const [metrics, setMetrics] = useState([])
  const [activeAlerts, setActiveAlerts] = useState([])
  const [alertHistory, setAlertHistory] = useState([])
  const [health, setHealth] = useState(null)
  const [errors, setErrors] = useState({})
  const [lastUpdated, setLastUpdated] = useState(null)
  const [refreshing, setRefreshing] = useState(false)
  const [busyContainer, setBusyContainer] = useState(null)
  const [toast, setToast] = useState(null)
  const [alertFilter, setAlertFilter] = useState('all')
  const [logDialog, setLogDialog] = useState(null)
  const [logsLoading, setLogsLoading] = useState(false)
  const [logsError, setLogsError] = useState('')

  const refresh = useCallback(async () => {
    setRefreshing(true)
    try {
      const results = await Promise.allSettled([fetchHealth(), fetchContainers(), fetchMetrics(), fetchActiveAlerts(), fetchAlertHistory()])
      const [healthResult, containersResult, metricsResult, activeResult, historyResult] = results
      const nextErrors = {}
      if (healthResult.status === 'fulfilled') setHealth(healthResult.value)
      else {
        const detail = healthResult.reason?.body?.detail
        if (detail?.dependencies) setHealth(detail)
        else { setHealth(null); nextErrors.health = healthResult.reason.message }
      }
      if (containersResult.status === 'fulfilled') setContainers(containersResult.value)
      else nextErrors.containers = containersResult.reason.message
      if (metricsResult.status === 'fulfilled') setMetrics(metricsResult.value)
      else nextErrors.metrics = metricsResult.reason.message
      if (activeResult.status === 'fulfilled') setActiveAlerts(activeResult.value)
      else nextErrors.alerts = activeResult.reason.message
      if (historyResult.status === 'fulfilled') setAlertHistory(historyResult.value)
      else nextErrors.history = historyResult.reason.message
      setErrors(nextErrors)
      setLastUpdated(new Date())
    } finally {
      setRefreshing(false)
    }
  }, [])

  useEffect(() => {
    let stopped = false
    let timer
    const poll = async () => {
      await refresh()
      if (!stopped) timer = window.setTimeout(poll, POLL_INTERVAL)
    }
    poll()
    return () => { stopped = true; window.clearTimeout(timer) }
  }, [refresh])

  useEffect(() => {
    if (!toast) return undefined
    const timer = window.setTimeout(() => setToast(null), 3500)
    return () => window.clearTimeout(timer)
  }, [toast])

  const metricsByName = useMemo(() => new Map(metrics.map((metric) => [metric.container_name, metric])), [metrics])
  const runningCount = containers.filter((container) => container.status === 'running').length
  const stoppedCount = containers.length - runningCount
  const averageCpu = useMemo(() => {
    const values = metrics.filter((metric) => metric.status === 'running' && Number.isFinite(metric.cpu_percent)).map((metric) => metric.cpu_percent)
    return values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : null
  }, [metrics])
  const averageMemory = useMemo(() => {
    const values = metrics.filter((metric) => metric.status === 'running' && Number.isFinite(metric.memory_percent)).map((metric) => metric.memory_percent)
    return values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : null
  }, [metrics])
  const visibleHistory = alertHistory.filter((alert) => alert.status === 'resolved' && (alertFilter === 'all' || alert.severity === alertFilter))

  async function runAction(container, action) {
    setBusyContainer(`${container.id}:${action}`)
    setToast(null)
    try {
      const result = await manageContainer(container.name, action)
      setToast({ kind: 'success', message: result.message || `${container.name} ${action} complete` })
      await refresh()
    } catch (error) {
      setToast({ kind: 'error', message: error.message })
    } finally {
      setBusyContainer(null)
    }
  }

  async function openContainerLogs(container) {
    setLogDialog({ container, data: null })
    setLogsLoading(true)
    setLogsError('')
    try {
      const data = await fetchContainerLogs(container.name)
      setLogDialog({ container, data })
    } catch (error) {
      setLogsError(error.message)
    } finally {
      setLogsLoading(false)
    }
  }

  const navItems = [{ id: 'overview', label: 'Overview', icon: 'overview' }, { id: 'containers', label: 'Containers', icon: 'containers', count: containers.length }, { id: 'analytics', label: 'Analytics', icon: 'analytics' }, { id: 'alerts', label: 'Alerts', icon: 'alerts', count: activeAlerts.length }]

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#overview" onClick={(event) => { event.preventDefault(); setView('overview') }}><span className="brand-mark"><span /><span /><span /></span><span className="brand-copy"><strong>InfraPulse</strong><small>INFRASTRUCTURE</small></span></a>
        <div className="workspace-label">WORKSPACE</div>
        <nav className="main-nav" aria-label="Main navigation">{navItems.map((item) => <button key={item.id} className={`nav-item ${view === item.id ? 'nav-item-active' : ''}`} onClick={() => setView(item.id)}><Icon name={item.icon} /><span>{item.label}</span>{item.count !== undefined && <span className="nav-count">{item.count}</span>}</button>)}</nav>
        <div className="sidebar-bottom"><div className="sidebar-note"><span className="note-icon">i</span><div><strong>Live infrastructure</strong><p>Data is collected directly from Docker Engine.</p></div></div><div className="profile-row"><span className="avatar">IP</span><span className="profile-text"><strong>Operations</strong><small>Administrator</small></span><span className="profile-menu">•••</span></div></div>
      </aside>

      <main className="main-area">
        <header className="topbar"><div className="breadcrumb"><span>InfraPulse</span><span className="crumb-separator">/</span><strong>{navItems.find((item) => item.id === view)?.label}</strong></div><div className="topbar-actions"><div className="service-health"><DependencyBadge name="Docker" status={health?.dependencies?.docker || 'unknown'} /><DependencyBadge name="MongoDB" status={health?.dependencies?.mongodb || 'unknown'} /></div><button className="refresh-button" onClick={refresh} disabled={refreshing} aria-label="Refresh dashboard"><Icon name="refresh" size={16} /><span>{refreshing ? 'Refreshing' : 'Refresh'}</span></button></div></header>

        <div className="page-content">
          {view === 'overview' && <>
            <section className="page-heading"><div><div className="eyebrow">INFRASTRUCTURE OVERVIEW</div><h1>Welcome to InfraPulse</h1><p>Here’s what’s happening across your Docker environment.</p></div><div className="updated-label"><span className="live-dot" />Live snapshot <span className="updated-divider">·</span> {lastUpdated ? lastUpdated.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : 'waiting for data'}</div></section>
            {(errors.containers || errors.metrics || errors.alerts) && <div className="inline-error"><strong>Some data could not be loaded.</strong> {errors.containers || errors.metrics || errors.alerts}</div>}
            <section className="summary-grid" aria-label="Infrastructure summary">
              <article className="summary-card"><div className="summary-card-top"><span className="summary-icon icon-indigo"><Icon name="containers" /></span><span className="summary-caption">TOTAL CONTAINERS</span></div><div className="summary-number">{errors.containers ? '—' : containers.length}</div><div className="summary-foot"><span className="tiny-status-dot green-dot" />{runningCount} running <span className="summary-muted">· {stoppedCount} stopped</span></div></article>
              <article className="summary-card"><div className="summary-card-top"><span className="summary-icon icon-cyan"><Icon name="cpu" /></span><span className="summary-caption">AVERAGE CPU</span></div><div className="summary-number">{averageCpu === null ? '—' : `${averageCpu.toFixed(1)}%`}</div><div className="summary-foot">Across running containers</div><div className="summary-meter"><span className="meter-cyan" style={{ width: `${averageCpu === null ? 0 : Math.min(100, averageCpu)}%` }} /></div></article>
              <article className="summary-card"><div className="summary-card-top"><span className="summary-icon icon-violet"><Icon name="memory" /></span><span className="summary-caption">AVERAGE MEMORY</span></div><div className="summary-number">{averageMemory === null ? '—' : `${averageMemory.toFixed(1)}%`}</div><div className="summary-foot">Of configured container limits</div><div className="summary-meter"><span className="meter-violet" style={{ width: `${averageMemory === null ? 0 : Math.min(100, averageMemory)}%` }} /></div></article>
              <article className="summary-card"><div className="summary-card-top"><span className="summary-icon icon-amber"><Icon name="alerts" /></span><span className="summary-caption">ACTIVE ALERTS</span></div><div className="summary-number">{errors.alerts ? '—' : activeAlerts.length}</div><div className="summary-foot">{activeAlerts.filter((alert) => alert.severity === 'critical').length} critical <span className="summary-muted">· {activeAlerts.filter((alert) => alert.severity === 'warning').length} warning</span></div></article>
            </section>
            <section className="content-grid"><article className="panel container-panel"><div className="panel-heading"><div><h2>Containers</h2><p>Current workload status and resource use</p></div><button className="text-button" onClick={() => setView('containers')}>View all <Icon name="arrow" size={14} /></button></div>{errors.containers && containers.length === 0 ? <EmptyState title="Backend unavailable" detail={errors.containers} /> : containers.length === 0 ? <EmptyState title="No containers found" detail="Start Docker containers to see them here." /> : <div className="container-list">{containers.slice(0, 5).map((container) => <ContainerRow key={container.id} container={container} metric={metricsByName.get(container.name)} compact />)}</div>}</article>
              <article className="panel alerts-panel"><div className="panel-heading"><div><h2>Active alerts</h2><p>Conditions that need attention</p></div><button className="text-button" onClick={() => setView('alerts')}>View all <Icon name="arrow" size={14} /></button></div>{errors.alerts && activeAlerts.length === 0 ? <EmptyState title="Alerts unavailable" detail={errors.alerts} /> : activeAlerts.length === 0 ? <EmptyState title="All clear" detail="No active alerts detected." /> : <div className="alert-list">{activeAlerts.slice(0, 4).map((alert) => <AlertRow key={alert.id} alert={alert} />)}</div>}</article></section>
            <div className="page-footnote"><Icon name="clock" size={14} /> Data refreshes every 15 seconds. Network figures are cumulative Docker byte counters.</div>
          </>}

          {view === 'containers' && <>
            <section className="page-heading"><div><div className="eyebrow">DOCKER ENGINE</div><h1>Containers</h1><p>Inspect resource usage and manage your running workloads.</p></div><div className="heading-count"><strong>{containers.length}</strong><span>containers</span></div></section>
            {errors.containers && <div className="inline-error"><strong>Container data unavailable.</strong> {errors.containers}</div>}
            <section className="panel table-panel"><div className="panel-heading table-heading"><div><h2>All containers <span className="heading-inline-count">{containers.length}</span></h2><p>Actions are sent to the connected Docker Engine.</p></div><span className="table-live"><span className="live-dot" />LIVE</span></div>{containers.length === 0 ? <EmptyState title={errors.containers ? 'Docker is unavailable' : 'No containers found'} detail={errors.containers || 'There are no containers to display.'} /> : <div className="table-scroll"><table><thead><tr><th>CONTAINER</th><th>STATUS</th><th>CPU</th><th>MEMORY</th><th>NETWORK RX / TX</th><th>ACTIONS</th></tr></thead><tbody>{containers.map((container) => <ContainerTableRow key={container.id} container={container} metric={metricsByName.get(container.name)} busy={busyContainer?.startsWith(`${container.id}:`)} onAction={runAction} onLogs={openContainerLogs} />)}</tbody></table></div>}</section>
            <div className="page-footnote"><Icon name="clock" size={14} /> Resource values are the latest Docker stats sample. Stopped containers do not have live metrics.</div>
          </>}

          {view === 'alerts' && <>
            <section className="page-heading"><div><div className="eyebrow">MONITORING EVENTS</div><h1>Alerts</h1><p>Threshold events detected by the backend and stored in MongoDB.</p></div><div className="heading-count alert-count"><strong>{activeAlerts.length}</strong><span>active now</span></div></section>
            {errors.alerts && <div className="inline-error"><strong>Active alerts unavailable.</strong> {errors.alerts}</div>}{errors.history && <div className="inline-error"><strong>Alert history unavailable.</strong> {errors.history}</div>}
            <section className="panel alerts-page-panel"><div className="panel-heading"><div><h2>Active alerts <span className="heading-inline-count">{activeAlerts.length}</span></h2><p>Alerts update as the backend evaluates container metrics.</p></div></div>{activeAlerts.length === 0 ? <EmptyState title="No active alerts" detail="When a monitored condition exceeds its configured threshold, it will appear here." /> : <div className="alerts-table-wrap"><table className="alerts-table"><thead><tr><th>SEVERITY</th><th>CONTAINER</th><th>CONDITION</th><th>VALUE</th><th>FIRST DETECTED</th><th>LAST UPDATED</th></tr></thead><tbody>{activeAlerts.map((alert) => <AlertTableRow key={alert.id} alert={alert} active />)}</tbody></table></div>}</section>
            <section className="panel alerts-page-panel history-panel"><div className="panel-heading"><div><h2>Resolved history <span className="heading-inline-count">{visibleHistory.length}</span></h2><p>Previously active alerts that have returned to normal.</p></div><select className="filter-select" value={alertFilter} onChange={(event) => setAlertFilter(event.target.value)} aria-label="Filter resolved alerts"><option value="all">All severities</option><option value="critical">Critical</option><option value="warning">Warning</option></select></div>{visibleHistory.length === 0 ? <EmptyState title="No resolved alerts yet" detail="Resolved events will be retained here as history." /> : <div className="alerts-table-wrap"><table className="alerts-table"><thead><tr><th>SEVERITY</th><th>CONTAINER</th><th>CONDITION</th><th>LAST VALUE</th><th>FIRST DETECTED</th><th>RESOLVED</th></tr></thead><tbody>{visibleHistory.map((alert) => <AlertTableRow key={alert.id} alert={alert} />)}</tbody></table></div>}</section>
          </>}

          {view === 'analytics' && <AnalyticsView containers={containers} metrics={metrics} />}
        </div>
        <footer className="app-footer"><span>InfraPulse <span className="footer-dot">·</span> Infrastructure monitoring</span><span>API <span className={`footer-api-dot ${health?.status === 'healthy' ? 'api-online' : 'api-offline'}`} /> {health?.status || (errors.health ? 'unavailable' : 'connecting')}</span></footer>
      </main>
      {toast && <div className={`toast toast-${toast.kind}`} role="status"><span className="toast-icon"><Icon name={toast.kind === 'success' ? 'check' : 'close'} size={16} /></span>{toast.message}<button onClick={() => setToast(null)} aria-label="Dismiss notification"><Icon name="close" size={14} /></button></div>}
      {logDialog && <ContainerLogsDialog container={logDialog.container} data={logDialog.data} loading={logsLoading} error={logsError} onClose={() => { setLogDialog(null); setLogsError('') }} />}
    </div>
  )
}

function ContainerRow({ container, metric, compact = false }) {
  return <div className={`container-row ${compact ? 'container-row-compact' : ''}`}><span className={`container-symbol ${container.status === 'running' ? 'symbol-running' : ''}`}><Icon name="containers" size={17} /></span><div className="container-main"><div className="container-title-line"><strong>{container.name}</strong><StatusBadge status={container.status} /></div><span className="container-image">{container.image?.[0] || 'Image tag unavailable'} <span>·</span> {container.id}</span></div><div className="container-metrics"><MetricBar label="CPU" value={metric?.cpu_percent} tone={metric?.cpu_percent >= 80 ? 'amber' : 'blue'} /><MetricBar label="MEMORY" value={metric?.memory_percent} tone={metric?.memory_percent >= 85 ? 'amber' : 'violet'} /></div></div>
}

function ContainerTableRow({ container, metric, busy, onAction, onLogs }) {
  const running = container.status === 'running'
  const metricError = Boolean(metric?.error)
  return <tr><td><div className="table-container-name"><span className={`container-symbol ${running ? 'symbol-running' : ''}`}><Icon name="containers" size={16} /></span><div><strong>{container.name}</strong><small>{container.image?.[0] || container.id}</small></div></div></td><td><StatusBadge status={container.status} /></td><td><MetricCell value={metric?.cpu_percent} suffix="%" error={metricError} /></td><td><MetricCell value={metric?.memory_usage_mb} suffix=" MB" precision={1} error={metricError} /></td><td><span className="network-value">{metricError ? 'Unavailable' : `${formatBytes(metric?.network_rx_bytes)} / ${formatBytes(metric?.network_tx_bytes)}`}</span><small className="network-caption">RX / TX cumulative</small></td><td><div className="action-group"><button className="action-button" onClick={() => onLogs(container)}>Logs</button>{running ? <><button className="action-button" onClick={() => onAction(container, 'restart')} disabled={busy}>Restart</button><button className="action-button action-danger" onClick={() => onAction(container, 'stop')} disabled={busy}>Stop</button></> : <button className="action-button action-start" onClick={() => onAction(container, 'start')} disabled={busy}>Start</button>}{busy && <span className="action-working">Working…</span>}</div></td></tr>
}

function ContainerLogsDialog({ container, data, loading, error, onClose }) {
  return <div className="logs-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}><section className="logs-dialog" role="dialog" aria-modal="true" aria-labelledby="logs-title"><header className="logs-dialog-header"><div><div className="eyebrow">DOCKER CONTAINER OUTPUT</div><h2 id="logs-title">{container.name} logs</h2><p>Latest 200 lines from Docker Engine</p></div><button className="logs-close" onClick={onClose} aria-label="Close logs">×</button></header>{data && <div className="logs-state-grid"><div><small>STATE</small><strong>{data.status || container.status}</strong></div><div><small>EXIT CODE</small><strong>{data.exit_code ?? '—'}</strong></div><div><small>OOM KILLED</small><strong>{data.oom_killed ? 'Yes' : 'No'}</strong></div><div><small>FINISHED</small><strong>{formatTime(data.finished_at)}</strong></div>{data.error && <div className="logs-exit-error"><small>DOCKER ERROR</small><strong>{data.error}</strong></div>}</div>}{error && <div className="inline-error"><strong>Could not load logs.</strong> {error}</div>}{loading ? <div className="logs-output-placeholder">Loading container logs…</div> : <pre className="logs-output">{data?.logs || (error ? '' : 'No output was returned by the container log driver.')}</pre>}<footer className="logs-dialog-footer">Docker provides the exit details it recorded. The exit code and logs may not identify the underlying application cause.</footer></section></div>
}

function MetricCell({ value, suffix, precision = 1, error }) {
  if (error) return <span className="unavailable-value" title="Metric collection failed">Unavailable</span>
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return <span className="muted-value">—</span>
  return <span className="metric-cell-value">{Number(value).toFixed(precision)}{suffix}</span>
}

function AlertRow({ alert }) {
  return <div className="alert-row"><span className={`severity-mark severity-${alert.severity}`}><Icon name="alerts" size={15} /></span><div className="alert-row-main"><div><strong>{alert.container_name}</strong><span className={`severity-label severity-text-${alert.severity}`}>{alert.severity}</span></div><p>{alert.message}</p><small>{formatTime(alert.last_seen)}</small></div></div>
}

function AlertTableRow({ alert, active = false }) {
  const percentage = alert.metric.includes('percent')
  return <tr><td><span className={`severity-pill severity-pill-${alert.severity}`}><span />{alert.severity}</span></td><td><strong className="alert-container-name">{alert.container_name}</strong><small className="alert-container-id">{alert.container_id.slice(0, 12)}</small></td><td><span className="alert-condition">{alert.alert_type.replaceAll('_', ' ')}</span><small className="alert-message">{alert.message}</small></td><td><strong>{Number(alert.current_value).toFixed(1)}{percentage ? '%' : ''}</strong><small className="alert-threshold">Threshold {Number(alert.threshold).toFixed(1)}{percentage ? '%' : ''}</small></td><td>{formatTime(alert.first_seen)}</td><td>{formatTime(active ? alert.last_seen : alert.resolved_at)}</td></tr>
}

export default App
