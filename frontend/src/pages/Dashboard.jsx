
import { useEffect, useState } from 'react'
import {
  Radio,
  Activity,
  AlertTriangle,
  Moon,
  TrendingUp,
  RefreshCw
} from 'lucide-react'
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer
} from 'recharts'
import { getDashboard } from '../services/api'
import StatCard from '../components/StatCard'
import '../styles/dashboard.css'

function Dashboard() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const fetchData = async () => {
    try {
      setLoading(true)
      setError('')

      const response = await getDashboard()
      setData(response)
    } catch (err) {
      setError('Unable to load dashboard. Check that Django is running.', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    fetchData()
  }, [])

  const summary = data?.summary || {}
  const traffic = data?.traffic || {}

  const chartData = Array.isArray(traffic)
    ? traffic
    : traffic.timeline || traffic.data || []

  const formatNumber = (value) => {
    if (value === undefined || value === null) return '--'
    return Number(value).toLocaleString('en-IN')
  }

  if (loading) {
    return <div className="loading-state">Loading dashboard...</div>
  }

  if (error) {
    return (
      <div className="error-state">
        {error}
        <br />
        <button className="primary-button" onClick={fetchData}>
          Retry
        </button>
      </div>
    )
  }

  return (
    <div className="page-content dashboard-page">
      <div className="page-heading dashboard-heading">
        <div>
          <h1>Network Overview</h1>
          <p>Monitor telecom network performance and health.</p>
        </div>

        <button className="refresh-button" onClick={fetchData}>
          <RefreshCw size={15} />
          Refresh
        </button>
      </div>

      <div className="stats-grid">
        <StatCard
          title="Total Cells"
          value={formatNumber(summary.total_cells)}
          subtitle="Cells in the network"
          icon={Radio}
          color="blue"
        />

        <StatCard
          title="Clean Readings"
          value={formatNumber(summary.clean_readings)}
          subtitle="After duplicate removal"
          icon={Activity}
          color="green"
        />

        <StatCard
          title="Total Traffic"
          value={
            summary.total_traffic_gb != null
              ? `${Number(summary.total_traffic_gb).toLocaleString('en-IN', {
                maximumFractionDigits: 2
              })} GB`
              : '--'
          }
          subtitle="Network traffic over 48 hours"
          icon={TrendingUp}
          color="purple"
        />

        <StatCard
          title="Total Incidents"
          value={formatNumber(summary.total_incidents)}
          subtitle={`${summary.unplanned_incidents ?? '--'} unplanned incidents`}
          icon={AlertTriangle}
          color="orange"
        />

        <StatCard
          title="Average PRB"
          value={
            summary.average_prb != null
              ? `${Number(summary.average_prb).toFixed(2)}%`
              : '--'
          }
          subtitle="Average resource utilization"
          icon={Activity}
          color="blue"
        />

        <StatCard
          title="Sleeping Cell Suspects"
          value={formatNumber(summary.sleeping_cells_count)}
          subtitle="Cells requiring investigation"
          icon={Moon}
          color="orange"
        />
      </div>

      <div className="dashboard-chart-grid">
        <section className="panel traffic-panel">
          <div className="chart-heading">
            <div>
              <h3 className="panel-title">Network Traffic</h3>
              <p>Traffic volume across the monitoring period</p>
            </div>
            <span className="chart-unit">GB</span>
          </div>

          {chartData.length > 0 ? (
            <div className="traffic-chart">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData}>
                  <defs>
                    <linearGradient id="trafficGradient" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#315cf5" stopOpacity={0.3} />
                      <stop offset="95%" stopColor="#315cf5" stopOpacity={0} />
                    </linearGradient>
                  </defs>

                  <CartesianGrid strokeDasharray="3 3" stroke="#edf0f5" />
                  <XAxis
                    dataKey="timestamp"
                    tick={{ fontSize: 10, fill: '#8994a7' }}
                    tickFormatter={(value) => {
                      if (!value) return ''
                      return String(value).slice(11, 16) || value
                    }}
                  />
                  <YAxis
                    tick={{ fontSize: 10, fill: '#8994a7' }}
                  />
                  <Tooltip />
                  <Area
                    type="monotone"
                    dataKey="traffic_gb"
                    name="Traffic"
                    stroke="#315cf5"
                    strokeWidth={2}
                    fill="url(#trafficGradient)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="empty-state">
              Traffic timeline data is not available.
            </div>
          )}
        </section>

        <section className="panel network-info-panel">
          <h3 className="panel-title">Monitoring Information</h3>

          <div className="info-row">
            <span>Monitoring duration</span>
            <strong>48 Hours</strong>
          </div>

          <div className="info-row">
            <span>Interval duration</span>
            <strong>5 Minutes</strong>
          </div>

          <div className="info-row">
            <span>Total intervals</span>
            <strong>576</strong>
          </div>

          <div className="info-row">
            <span>Handover reference</span>
            <strong>NOC-5194</strong>
          </div>

          <div className="monitoring-status">
            <span></span>
            Pipeline data available
          </div>
        </section>
      </div>
    </div>
  )
}

export default Dashboard
