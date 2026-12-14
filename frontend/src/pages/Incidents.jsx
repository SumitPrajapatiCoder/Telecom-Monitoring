import  { useEffect, useMemo, useState } from 'react'
import { Search, RefreshCw, AlertTriangle } from 'lucide-react'
import { getIncidents } from '../services/api'
import '../styles/incidents.css';


function Incidents() {
  const [incidents, setIncidents] = useState([])
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState(null)

  const fetchData = async () => {
    try {
      setLoading(true)
      setError('')

      const response = await getIncidents()
      const list = Array.isArray(response)
        ? response
        : response.incidents || response.results || []

      setIncidents(list)
    } catch (err) {
      setError('Unable to load incidents. Check the backend API.',err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    fetchData()
  }, [])

  const filteredIncidents = useMemo(() => {
    return incidents.filter((incident) => {
      const cell = incident.cell_id || ''
      const site = incident.site_id || ''
      const searchMatch = `${cell} ${site}`.toLowerCase().includes(search.toLowerCase())

      const planned = incident.classification === 'planned' ||
        incident.type === 'planned' ||
        incident.planned === true

      const filterMatch =
        filter === 'all' ||
        (filter === 'planned' && planned) ||
        (filter === 'unplanned' && !planned)

      return searchMatch && filterMatch
    })
  }, [incidents, search, filter])

  const isPlanned = (incident) => {
    return incident.classification === 'planned' ||
      incident.type === 'planned' ||
      incident.planned === true
  }

  if (loading) {
    return <div className="loading-state">Loading incidents...</div>
  }

  return (
    <div className="page-content incidents-page">
      <div className="page-heading incidents-heading">
        <div>
          <h1>Network Incidents</h1>
          <p>Investigate network downtime and incident classification.</p>
        </div>

        <button className="refresh-button" onClick={fetchData}>
          <RefreshCw size={15} />
          Refresh
        </button>
      </div>

      {error && <div className="error-state">{error}</div>}

      <div className="incident-summary">
        <div className="incident-summary-card">
          <span>Total Incidents</span>
          <strong>{incidents.length}</strong>
        </div>

        <div className="incident-summary-card">
          <span>Planned</span>
          <strong className="planned-number">
            {incidents.filter(isPlanned).length}
          </strong>
        </div>

        <div className="incident-summary-card">
          <span>Unplanned</span>
          <strong className="unplanned-number">
            {incidents.filter((item) => !isPlanned(item)).length}
          </strong>
        </div>
      </div>

      <section className="panel incidents-panel">
        <div className="incident-toolbar">
          <div className="incident-search">
            <Search size={16} />
            <input
              type="text"
              placeholder="Search cell or site..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>

          <select
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          >
            <option value="all">All Incidents</option>
            <option value="planned">Planned</option>
            <option value="unplanned">Unplanned</option>
          </select>
        </div>

        {filteredIncidents.length === 0 ? (
          <div className="empty-state">
            <AlertTriangle size={25} />
            <p>No matching incidents found.</p>
          </div>
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Cell ID</th>
                  <th>Site ID</th>
                  <th>Start Time</th>
                  <th>End Time</th>
                  <th>Duration</th>
                  <th>Classification</th>
                  <th>Details</th>
                </tr>
              </thead>

              <tbody>
                {filteredIncidents.map((incident, index) => (
                  <tr key={incident.id || `${incident.cell_id}-${incident.start}-${index}`}>
                    <td className="cell-id">
                      {incident.cell_id || '--'}
                    </td>
                    <td>{incident.site_id || '--'}</td>
                    <td>{incident.start || '--'}</td>
                    <td>{incident.end || '--'}</td>
                    <td>
                      {incident.intervals != null
                        ? `${incident.intervals * 5} min`
                        : '--'}
                    </td>
                    <td>
                      <span className={`incident-badge ${isPlanned(incident) ? 'planned' : 'unplanned'}`}>
                        {isPlanned(incident) ? 'Planned' : 'Unplanned'}
                      </span>
                    </td>
                    <td>
                      <button
                        className="details-button"
                        onClick={() => setSelected(incident)}
                      >
                        View
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {selected && (
        <div className="modal-backdrop" onClick={() => setSelected(null)}>
          <div className="incident-modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-heading">
              <h3>Incident Details</h3>
              <button onClick={() => setSelected(null)}>×</button>
            </div>

            <div className="incident-detail-grid">
              {Object.entries(selected).map(([key, value]) => (
                <div key={key} className="incident-detail-item">
                  <span>{key.replaceAll('_', ' ')}</span>
                  <strong>
                    {typeof value === 'object'
                      ? JSON.stringify(value)
                      : String(value ?? '--')}
                  </strong>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export default Incidents
