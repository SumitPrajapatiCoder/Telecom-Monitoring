
import { useEffect, useRef, useState } from 'react'
import '../styles/heatmapCanvas.css'


const COLORS = {
    healthy: '#22b77a',
    down: '#ed5555',
    sleeping_suspect: '#f2a33a',
    missing: '#dce2eb',
    decommissioned: '#8290a5',
    degraded: '#e5c34b',
    incident: '#ed5555'
}

function HeatmapCanvas({ cells }) {
    const canvasRef = useRef(null)
    const [tooltip, setTooltip] = useState(null)

    const intervalCount = 576
    const rowHeight = 4
    const canvasHeight = Math.max(cells.length * rowHeight, 4)

    useEffect(() => {
        const canvas = canvasRef.current
        if (!canvas) return

        const width = intervalCount
        const height = canvasHeight
        const ratio = window.devicePixelRatio || 1

        canvas.width = width * ratio
        canvas.height = height * ratio
        canvas.style.width = '100%'
        canvas.style.height = `${height}px`

        const context = canvas.getContext('2d')
        context.scale(ratio, ratio)
        context.clearRect(0, 0, width, height)

        cells.forEach((cell, rowIndex) => {
            const statuses = cell.interval_status || []

            statuses.forEach((status, columnIndex) => {
                context.fillStyle = COLORS[status] || COLORS.missing
                context.fillRect(columnIndex, rowIndex * rowHeight, 1, rowHeight)
            })
        })
    }, [cells, canvasHeight])

    const handleMouseMove = (event) => {
        const canvas = canvasRef.current
        if (!canvas || cells.length === 0) return

        const rect = canvas.getBoundingClientRect()

        const column = Math.floor(
            ((event.clientX - rect.left) / rect.width) * intervalCount
        )

        const row = Math.floor(
            (event.clientY - rect.top) / rect.height * cells.length
        )

        const cell = cells[row]
        if (!cell || column < 0 || column >= intervalCount) {
            setTooltip(null)
            return
        }

        const status = cell.interval_status?.[column] || 'missing'

        setTooltip({
            cellId: cell.cell_id,
            status,
            interval: column,
            x: event.clientX,
            y: event.clientY
        })
    }

    return (
        <div className="heatmap-wrapper">
            <div className="heatmap-axis-label">
                <span>Cell rows: {cells.length}</span>
                <span>Time intervals: {intervalCount}</span>
            </div>

            <div className="heatmap-canvas-container">
                <canvas
                    ref={canvasRef}
                    className="heatmap-canvas"
                    onMouseMove={handleMouseMove}
                    onMouseLeave={() => setTooltip(null)}
                />
            </div>

            {tooltip && (
                <div className="heatmap-tooltip">
                    <strong>{tooltip.cellId}</strong>
                    <span>Interval: {tooltip.interval + 1} / 576</span>
                    <span>Status: {tooltip.status.replaceAll('_', ' ')}</span>
                </div>
            )}
        </div>
    )
}

export default HeatmapCanvas
