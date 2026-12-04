import { useEffect, useMemo, useState } from 'react'
import { fetchMetricHistory, fetchMetricRankings } from './api'
import './Analytics.css'

const periodLabels = { '1h': 'Last hour', '24h': 'Last 24 hours', '7d': 'Last 7 days' }
const rankingLabels = {
  cpu_percent: 'CPU average',
  memory_percent: 'Memory average',
  memory_usage_bytes: 'Memory used',
  network_rx_bytes: 'Network received',
  network_tx_bytes: 'Network sent',
}

function bytesLabel(value) {
  if (value == null || !Number.isFinite(Number(value))) return '—'
  const bytes = Number(value)
  if (bytes < 1024) return `${bytes} B`
  const units = ['KB', 'MB', 'GB', 'TB']
  let amount = bytes / 1024
  let index = 0
  while (amount >= 1024 && index < units.length - 1) { amount /= 1024; index += 1 }
  return `${amount.toFixed(1)} ${units[index]}`
}

function rankValue(row, metric) {
  if (metric === 'network_rx_bytes' || metric === 'network_tx_bytes') return bytesLabel(row.total_bytes)
  if (metric === 'memory_usage_bytes') return `${bytesLabel(row.average)} avg`
  return row.average == null ? '—' : `${Number(row.average).toFixed(1)}% avg`
}

function peakValue(row, metric) {
  if (metric === 'network_rx_bytes' || metric === 'network_tx_bytes') return `${row.samples} samples`
  if (metric === 'memory_usage_bytes') return `${bytesLabel(row.peak)} peak`
  return row.peak == null ? '—' : `${Number(row.peak).toFixed(1)}% peak`
}

function TrendChart({ title, points, field, color }) {
  const samples = points
    .filter((point) => point.status === 'running' && Number.isFinite(point[field]))
    .map((point) => ({ time: point.captured_at, value: point[field] }))
  const width = 680
  const height = 210
  const left = 38
  const right = 12
  const top = 18
  const bottom = 31
  const chartWidth = width - left - right
  const chartHeight = height - top - bottom
  const values = samples.map((sample) => sample.value)
  const maximum = field.endsWith('_percent') ? 100 : Math.max(1, ...values)
  const coords = samples.map((sample, index) => ({
    ...sample,
    x: left + (samples.length === 1 ? chartWidth / 2 : index / (samples.length - 1) * chartWidth),
    y: top + chartHeight - Math.min(100, Math.max(0, sample.value / maximum * 100)) / 100 * chartHeight,
  }))
  const path = coords.map((point, index) => `${index === 0 ? 'M' : 'L'}${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(' ')
  const firstTime = samples.length ? new Date(samples[0].time) : null
  const lastTime = samples.length ? new Date(samples[samples.length - 1].time) : null
  const timeLabel = (date) => date ? date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : ''

  return (
    <article className="panel trend-panel">
      <div className="trend-heading"><div><h2>{title}</h2><p>One-minute stored snapshots · {samples.length} samples</p></div><span className="trend-unit">{field.endsWith('_percent') ? '%' : 'MB'}</span></div>
      {samples.length === 0 ? <div className="trend-empty">No metric history for this container and period yet.</div> : <div className="trend-chart-wrap"><svg className="trend-chart" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${title} metric history chart`}>
        {[0, 1, 2, 3, 4].map((step) => {
          const y = top + step * chartHeight / 4
          const label = (maximum * (4 - step) / 4).toFixed(field.endsWith('_percent') ? 0 : 1)
          return <g key={step}><line x1={left} x2={width - right} y1={y} y2={y} className="chart-gridline" /><text x={left - 8} y={y + 3} textAnchor="end" className="chart-axis-label">{label}</text></g>
        })}
        <path d={path} fill="none" stroke={color} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
        {coords.length === 1 && <circle cx={coords[0].x} cy={coords[0].y} r="4" fill={color} />}
        {coords.length > 1 && <><text x={left} y={height - 8} className="chart-axis-label">{timeLabel(firstTime)}</text><text x={width - right} y={height - 8} textAnchor="end" className="chart-axis-label">{timeLabel(lastTime)}</text></>}
      </svg></div>}
    </article>
  )
}

export default function AnalyticsView({ containers, metrics }) {
  const metricsByName = useMemo(() => new Map(metrics.map((metric) => [metric.container_name, metric])), [metrics])
  const options = useMemo(() => containers.flatMap((container) => {
    const metric = metricsByName.get(container.name)
    return metric?.container_id ? [{ id: metric.container_id, name: container.name }] : []
  }), [containers, metricsByName])
  const [selectedContainerId, setSelectedContainerId] = useState('')
  const [period, setPeriod] = useState('24h')
  const [rankingMetric, setRankingMetric] = useState('cpu_percent')
  const [history, setHistory] = useState([])
  const [rankings, setRankings] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const activeContainerId = options.some((option) => option.id === selectedContainerId)
    ? selectedContainerId
    : options[0]?.id || ''

  useEffect(() => {
    if (!activeContainerId) return undefined
    let cancelled = false
    const load = () => {
      setLoading(true)
      setError('')
      Promise.allSettled([
        fetchMetricHistory(activeContainerId, period),
        fetchMetricRankings(rankingMetric, period),
      ]).then(([historyResult, rankingResult]) => {
        if (cancelled) return
        const failures = []
        if (historyResult.status === 'fulfilled') setHistory(historyResult.value)
        else { setHistory([]); failures.push(historyResult.reason.message) }
        if (rankingResult.status === 'fulfilled') setRankings(rankingResult.value)
        else { setRankings([]); failures.push(rankingResult.reason.message) }
        setError(failures.join(' '))
        setLoading(false)
      })
    }
    load()
    const refreshTimer = window.setInterval(load, 60_000)
    return () => { cancelled = true; window.clearInterval(refreshTimer) }
  }, [activeContainerId, period, rankingMetric])

  const selectedContainer = options.find((option) => option.id === activeContainerId)

  return (
    <>
      <section className="page-heading analytics-heading"><div><div className="eyebrow">HISTORICAL RESOURCE USAGE</div><h1>Analytics</h1><p>Compare container resource use over time using stored Docker measurements.</p></div><div className="analytics-controls">
        <label>CONTAINER<select value={activeContainerId} onChange={(event) => setSelectedContainerId(event.target.value)} disabled={!options.length}>{options.length ? options.map((option) => <option key={option.id} value={option.id}>{option.name}</option>) : <option value="">Waiting for container data</option>}</select></label>
        <label>PERIOD<select value={period} onChange={(event) => setPeriod(event.target.value)}>{Object.entries(periodLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
      </div></section>

      {error && <div className="inline-error"><strong>Analytics data unavailable.</strong> {error}</div>}
      {!options.length && <div className="panel analytics-empty"><strong>No container metrics available</strong><p>Start the backend and wait for a live metrics sample. History begins collecting after that.</p></div>}

      <section className="analytics-chart-grid">
        <TrendChart title="CPU utilization" points={history} field="cpu_percent" color="#41b8a5" />
        <TrendChart title="Memory utilization" points={history} field="memory_percent" color="#9271cb" />
      </section>

      <section className="panel ranking-panel">
        <div className="panel-heading ranking-heading"><div><h2>Resource comparison</h2><p>Ranked by {rankingLabels[rankingMetric].toLowerCase()} over {periodLabels[period].toLowerCase()}.</p></div><label className="ranking-filter">RANK BY<select value={rankingMetric} onChange={(event) => setRankingMetric(event.target.value)}>{Object.entries(rankingLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label></div>
        {loading ? <div className="ranking-loading">Loading stored measurements…</div> : rankings.length === 0 ? <div className="ranking-loading">No measurements are available for this period yet.</div> : <div className="ranking-list">{rankings.map((row, index) => <div className="ranking-row" key={`${row.container_id}-${row.metric}`}><span className={`ranking-place ${index === 0 ? 'ranking-top' : ''}`}>{String(index + 1).padStart(2, '0')}</span><span className="ranking-name"><strong>{row.container_name}</strong><small>{row.container_id.slice(0, 12)} · {row.samples} samples</small></span><span className="ranking-stat"><strong>{rankValue(row, rankingMetric)}</strong><small>{peakValue(row, rankingMetric)}</small></span><span className="ranking-bar-track"><span style={{ width: `${Math.max(3, Math.min(100, rankingMetric.includes('network') ? (rankings[0].total_bytes ? row.total_bytes / rankings[0].total_bytes * 100 : 0) : (rankings[0].average ? row.average / rankings[0].average * 100 : 0)))}%` }} /></span></div>)}</div>}
        <div className="ranking-footnote">Network rankings use changes in Docker’s cumulative byte counters; counter resets are treated as container restarts.</div>
      </section>
      <div className="page-footnote">History retention is configured on the backend. New history starts when metric collection is running; past live metrics are not backfilled.</div>
      {selectedContainer && <span className="analytics-selected" aria-live="polite">Viewing {selectedContainer.name}</span>}
    </>
  )
}
