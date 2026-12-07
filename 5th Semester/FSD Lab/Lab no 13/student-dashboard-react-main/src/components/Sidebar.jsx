import { useDashboard } from '../context/DashboardContext';

const navigation = [
  { id: 'dashboard', icon: '📊', label: 'Dashboard' },
  { id: 'students', icon: '🎓', label: 'Students' },
  { id: 'courses', icon: '📚', label: 'Courses' },
  { id: 'attendance', icon: '📋', label: 'Attendance' },
  { id: 'settings', icon: '⚙️', label: 'Settings' },
];

// Sidebar reads the system online/offline status from context (useDashboard)
// instead of props — the value is shared with the Header and Settings page
// through the DashboardProvider in App.jsx.
function Sidebar({ isCollapsed, onToggle, activePage, onNavigate }) {
  const { isOnline, toggleSystem } = useDashboard();
  return (
    <aside className={`sidebar ${isCollapsed ? 'collapsed' : ''}`}>
      <div>
        <div className="sidebar-brand">
          <span className="brand-icon">🏛️</span>
          <div className="brand-text"><span className="brand-title">CampusHub</span><span className="brand-subtitle">University Portal</span></div>
        </div>
        <button type="button" className="sidebar-toggle" onClick={onToggle} aria-label={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}>{isCollapsed ? '»' : '«'}</button>
        <nav className="sidebar-nav"><ul className="nav-list">
          {navigation.map((item) => (
            <li key={item.id}>
              <button type="button" className={`nav-item ${activePage === item.id ? 'active' : ''}`} onClick={() => onNavigate(item.id)} title={item.label}>
                <span className="nav-icon">{item.icon}</span><span className="nav-label">{item.label}</span>
              </button>
            </li>
          ))}
        </ul></nav>
      </div>
      <div className="sidebar-footer">
        <div className="system-status"><span className={`status-dot ${isOnline ? '' : 'offline'}`}></span><span className="status-text">System {isOnline ? 'Online' : 'Offline'}</span></div>
        <button type="button" className={`system-toggle ${isOnline ? 'is-online' : 'is-offline'}`} onClick={toggleSystem} aria-pressed={isOnline}>
          <span className="toggle-knob" />{isOnline ? 'Switch Offline' : 'Switch Online'}
        </button>
        <p className="system-version">CampusHub v1.0 • Fall 2026</p>
      </div>
    </aside>
  );
}
export default Sidebar;
