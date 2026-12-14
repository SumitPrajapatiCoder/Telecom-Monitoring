
import { useEffect, useState } from 'react'
import { Moon, RefreshCw, Search } from 'lucide-react'
import { getSleepingCells } from '../services/api'
import '../styles/sleepingCells.css';

function SleepingCells() {
  const [cells, setCells] = useState([])
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const fetchData = async () => {
    try {
      setLoading(true)
      setError('')

      const response = await getSleepingCells()

      const list = Array.isArray(response)
        ? response
        : response.sleeping_cells || response.cells || response.results || []

      setCells(list)
    } catch (err) {
      setError('Unable to load sleeping-cell data.',err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    fetchData()
  }, [])

  const filteredCells = cells.filter((cell) =>
    String(cell.cell_id || '')
      .toLowerCase()
      .includes(search.toLowerCase())
  )

  if (loading) {
    return <div className="loading-state">Loading sleeping cells...</div>
  }

  return (
    <div className="page-content sleeping-page">
      <div className="page-heading sleeping-heading">
        <div>
          <h1>Sleeping Cell Detection</h1>
          <p>Identify available cells with suspiciously low traffic.</p>
        </div>

        <button className="refresh-button" onClick={fetchData}>
          <RefreshCw size={15} />
          Refresh
        </button>
      </div>

      {error && <div className="error-state">{error}</div>}

      <div className="sleeping-intro">
        <div className="sleeping-intro-icon">
          <Moon size={25} />
        </div>

        <div>
          <h3>Sleeping Cell Suspects</h3>
          <p>
            These cells may be available but have no traffic during periods
            when they would normally carry traffic.
          </p>
        </div>

        <strong>{cells.length}</strong>
      </div>

      <section className="panel sleeping-panel">
        <div className="sleeping-toolbar">
          <h3 className="panel-title">Detected Cells</h3>

          <div className="sleeping-search">
            <Search size={16} />
            <input
              placeholder="Search cell ID..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
        </div>

        {filteredCells.length === 0 ? (
          <div className="empty-state">
            No sleeping-cell suspects found.
          </div>
        ) : (
          <div className="sleeping-grid">
            {filteredCells.map((cell, index) => (
              <div
                className="sleeping-cell-card"
                key={cell.cell_id || index}
              >
                <div className="sleeping-card-top">
                  <div className="sleeping-card-icon">
                    <Moon size={19} />
                  </div>

                  <span className="suspect-badge">Suspect</span>
                </div>

                <h3>{cell.cell_id || '--'}</h3>

                <div className="sleeping-evidence">
                  <div>
                    <span>Site ID</span>
                    <strong>{cell.site_id || '--'}</strong>
                  </div>

                  <div>
                    <span>Suspicious intervals</span>
                    <strong>
                      {cell.suspicious_intervals ??
                        cell.intervals ??
                        '--'}
                    </strong>
                  </div>

                  <div>
                    <span>Duration</span>
                    <strong>
                      {cell.duration_minutes != null
                        ? `${cell.duration_minutes} min`
                        : cell.intervals != null
                          ? `${cell.intervals * 5} min`
                          : '--'}
                    </strong>
                  </div>
                </div>

                <div className="evidence-box">
                  <strong>Detection evidence</strong>
                  <p>
                    {cell.evidence ||
                      cell.reason ||
                      'Available cell with zero traffic during a period where previous-day traffic was observed.'}
                  </p>
                </div>

                {cell.start && (
                  <div className="sleeping-time">
                    Start: {cell.start}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}

export default SleepingCells
