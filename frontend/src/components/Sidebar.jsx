import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard,
  AlertTriangle,
  Activity,
  Moon,
  Radio,
  X
} from 'lucide-react'
import '../styles/sidebar.css'

function Sidebar({ open, onClose }) {
  const menuItems = [
    {
      name: 'Dashboard',
      path: '/',
      icon: LayoutDashboard
    },
    {
      name: 'Incidents',
      path: '/incidents',
      icon: AlertTriangle
    },
    {
      name: 'Sleeping Cells',
      path: '/sleeping-cells',
      icon: Moon
    },
    {
      name: 'Network Heatmap',
      path: '/heatmap',
      icon: Activity
    }
  ]

  return (
    <>
      {open && (
        <div className="sidebar-overlay" onClick={onClose}></div>
      )}

      <aside className={`sidebar ${open ? 'sidebar-open' : ''}`}>
        <div className="sidebar-brand">
          <div className="brand-icon">
            <Radio size={23} />
          </div>

          <div>
            <h2>Telecom<span>Watch</span></h2>
            <p>NETWORK MONITORING</p>
          </div>

          <button className="sidebar-close" onClick={onClose}>
            <X size={20} />
          </button>
        </div>

        <div className="sidebar-section-label">
          MAIN MENU
        </div>

        <nav className="sidebar-nav">
          {menuItems.map((item) => {
            const Icon = item.icon

            return (
              <NavLink
                key={item.path}
                to={item.path}
                end={item.path === '/'}
                onClick={onClose}
                className={({ isActive }) =>
                  `sidebar-link ${isActive ? 'active' : ''}`
                }
              >
                <Icon size={19} />
                <span>{item.name}</span>
              </NavLink>
            )
          })}
        </nav>

        <div className="sidebar-footer">
          <div className="connection-dot"></div>
          <div>
            <strong>Monitoring Active</strong>
            <p>Handover: NOC-5194</p>
          </div>
        </div>
      </aside>
    </>
  )
}

export default Sidebar
