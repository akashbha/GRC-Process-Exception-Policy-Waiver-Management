import { NavLink } from 'react-router-dom'
import { LayoutDashboard, Flame, Table, FileText, UserCircle } from 'lucide-react'
import { useAuth } from '../contexts/AuthContext'

export default function Navbar() {
  const { role, setRole } = useAuth()
  const navItems = [
    { label: 'Portfolio', path: '/', icon: LayoutDashboard },
    { label: 'Risk Heatmap', path: '/heatmap', icon: Flame },
    { label: 'Registry', path: '/registry', icon: Table },
    { label: 'Audit Report', path: '/audit', icon: FileText },
  ]

  return (
    <aside className="fixed top-0 bottom-0 left-0 w-60 bg-sg-dark text-white flex flex-col justify-between z-30 border-r border-white/10">
      <div>
        {/* TOP SECTION: Logo area */}
        <div className="p-6">
          <div className="h-[3px] bg-sg-red w-12 mb-3"></div>
          <h1 className="text-[18px] font-bold text-white leading-tight">GRC Manager</h1>
          <p className="text-gray-400 text-[11px] font-medium tracking-wide">Societe Generale — PS1</p>
        </div>

        {/* NAV LINKS */}
        <nav className="px-4 py-2">
          {navItems.map((item) => {
            const IconComponent = item.icon
            return (
              <NavLink
                key={item.path}
                to={item.path}
                className={({ isActive }) =>
                  `flex items-center gap-[10px] py-[10px] px-[16px] rounded-[6px] text-[13px] font-medium cursor-pointer mb-[4px] transition-all duration-150 ${
                    isActive
                      ? 'bg-white/10 text-white border-l-[3px] border-sg-red rounded-l-none'
                      : 'text-gray-400 hover:text-white hover:bg-white/5 border-l-[3px] border-transparent'
                  }`
                }
              >
                <IconComponent size={16} />
                <span>{item.label}</span>
              </NavLink>
            )
          })}
        </nav>
      </div>

      {/* ROLE SIMULATION */}
      <div className="px-6 py-4 border-t border-white/5">
        <label className="text-gray-400 text-[11px] uppercase tracking-wider font-semibold flex items-center gap-1.5 mb-2">
          <UserCircle size={14} /> Act As:
        </label>
        <select 
          value={role} 
          onChange={(e) => setRole(e.target.value)}
          className="w-full bg-black/20 border border-white/10 text-white text-xs rounded-md px-2 py-1.5 focus:outline-none focus:border-sg-red cursor-pointer"
        >
          <option value="Requester">Requester</option>
          <option value="Approver">Approver</option>
          <option value="Security Lead">Security Lead</option>
          <option value="Auditor">Auditor</option>
        </select>
      </div>

      {/* BOTTOM SECTION */}
      <div className="p-6 border-t border-white/5">
        <div className="text-gray-400 text-[11px] uppercase tracking-wider font-semibold">Reference date</div>
        <div className="text-sg-red font-bold text-[14px] mt-0.5">2026-06-20</div>
        <div className="text-green-400 text-[11px] font-medium mt-1 flex items-center gap-1">
          <span>FastAPI :8000</span>
          <span>✓</span>
        </div>
      </div>
    </aside>
  )
}
