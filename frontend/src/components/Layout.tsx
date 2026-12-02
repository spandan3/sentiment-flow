import { NavLink, Outlet } from 'react-router-dom'
import { LayoutDashboard, ListChecks, Upload } from 'lucide-react'

export default function Layout() {
  return (
    <div className="app">
      <header className="topbar">
        <div className="topbar-inner">
          <NavLink to="/" className="brand">
            <svg viewBox="0 0 32 32" width="28" height="28" aria-hidden>
              <rect width="32" height="32" rx="8" fill="var(--accent)" />
              <path
                d="M5 20c3 0 4-8 7-8s3 10 6 10 4-12 9-12"
                fill="none"
                stroke="#fff"
                strokeWidth="2.6"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
            <span>SentimentFlow</span>
          </NavLink>
          <nav className="nav">
            <NavLink to="/" end>
              <LayoutDashboard size={16} aria-hidden /> Dashboard
            </NavLink>
            <NavLink to="/calls">
              <ListChecks size={16} aria-hidden /> Calls
            </NavLink>
            <NavLink to="/upload" className="nav-cta">
              <Upload size={16} aria-hidden /> Analyse a call
            </NavLink>
          </nav>
        </div>
      </header>
      <main className="container">
        <Outlet />
      </main>
    </div>
  )
}
