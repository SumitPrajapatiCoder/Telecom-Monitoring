
import  { useState } from 'react'
import { BrowserRouter, Routes, Route } from 'react-router-dom'

import Sidebar from './components/Sidebar'
import Navbar from './components/Navbar'

import Dashboard from './pages/Dashboard'
import Incidents from './pages/Incidents'
import SleepingCells from './pages/SleepingCells'
import NetworkHeatmap from './pages/NetworkHeatmap'

import './App.css'

function App() {
  const [sidebarOpen, setSidebarOpen] = useState(false)

  return (
    <BrowserRouter>
      <div className="app-layout">
        <Sidebar
          open={sidebarOpen}
          onClose={() => setSidebarOpen(false)}
        />

        <div className="main-layout">
          <Navbar onMenuClick={() => setSidebarOpen(true)} />

          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/incidents" element={<Incidents />} />
            <Route path="/sleeping-cells" element={<SleepingCells />} />
            <Route path="/heatmap" element={<NetworkHeatmap />} />
            <Route path="*" element={<Dashboard />} />
          </Routes>
        </div>
      </div>
    </BrowserRouter>
  )
}

export default App
