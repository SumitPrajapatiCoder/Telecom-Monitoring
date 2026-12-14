
import { useEffect, useState } from 'react'
import { RefreshCw } from 'lucide-react'
import { getCells } from '../services/api'
import HeatmapCanvas from '../components/HeatmapCanvas'
import '../styles/networkHeatmap.css';

function NetworkHeatmap() {
    const [cells, setCells] = useState([])
    const [loading, setLoading] = useState(true)
    const [error, setError] = useState('')

    const fetchData = async () => {
        try {
            setLoading(true)
            setError('')

            const response = await getCells()
            const list = Array.isArray(response)
                ? response
                : response.cells || response.results || []

            setCells(list)
        } catch (err) {
            setError('Unable to load cell timeline data.',err)
        } finally {
            setLoading(false)
        }
    }

    useEffect(() => {
        // eslint-disable-next-line react-hooks/set-state-in-effect
        fetchData()
    }, [])

    const legends = [
        ['Healthy', '#22b77a'],
        ['Down', '#ed5555'],
        ['Sleeping', '#f2a33a'],
        ['Missing', '#dce2eb'],
        ['Decommissioned', '#8290a5'],
        ['Degraded', '#e5c34b']
    ]

    return (
        <div className="page-content heatmap-page">
            <div className="page-heading heatmap-heading">
                <div>
                    <h1>Network Heatmap</h1>
                    <p>Visualize cell health across 48 hours of monitoring.</p>
                </div>

                <button className="refresh-button" onClick={fetchData}>
                    <RefreshCw size={15} />
                    Refresh
                </button>
            </div>

            <div className="heatmap-summary">
                <div>
                    <strong>{cells.length}</strong>
                    <span>Total Cells</span>
                </div>

                <div>
                    <strong>576</strong>
                    <span>Intervals</span>
                </div>

                <div>
                    <strong>48 Hours</strong>
                    <span>Monitoring Period</span>
                </div>
            </div>

            <section className="panel heatmap-panel">
                <div className="heatmap-panel-heading">
                    <div>
                        <h3 className="panel-title">Cell Status Timeline</h3>
                        <p>Each horizontal row represents one telecom cell.</p>
                    </div>
                    <span className="heatmap-period">5-minute intervals</span>
                </div>

                <div className="heatmap-legend">
                    {legends.map(([label, color]) => (
                        <div key={label} className="legend-item">
                            <span style={{ backgroundColor: color }}></span>
                            {label}
                        </div>
                    ))}
                </div>

                {loading ? (
                    <div className="loading-state">Loading cell timelines...</div>
                ) : error ? (
                    <div className="error-state">{error}</div>
                ) : cells.length === 0 ? (
                    <div className="empty-state">No cell timeline data available.</div>
                ) : (
                    <>
                        <HeatmapCanvas cells={cells} />

                        <div className="heatmap-time-axis">
                            <span>Dec 07, 00:00 UTC</span>
                            <span>Dec 08, 00:00 UTC</span>
                            <span>Dec 09, 00:00 UTC</span>
                        </div>
                    </>
                )}
            </section>
        </div>
    )
}

export default NetworkHeatmap
