import { Menu, Bell, Search } from 'lucide-react'
import '../styles/navbar.css'

function Navbar({ onMenuClick }) {
  return (
    <header className="navbar">
      <div className="navbar-left">
        <button className="menu-button" onClick={onMenuClick}>
          <Menu size={22} />
        </button>

        <div className="navbar-search">
          <Search size={17} />
          <input
            type="text"
            placeholder="Search network..."
          />
        </div>
      </div>

      <div className="navbar-right">
        <div className="system-status">
          <span></span>
          System Online
        </div>

        <button className="notification-button" aria-label="Notifications">
          <Bell size={19} />
        </button>

        <div className="user-avatar">NOC</div>
      </div>
    </header>
  )
}

export default Navbar
