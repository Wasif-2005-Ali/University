import { useDashboard } from '../context/DashboardContext';

// Header reads the portal settings from context (useDashboard) instead of
// receiving them as props — the settings live in App and are shared through
// the DashboardProvider, so this component works at any depth of the tree.
function Header({ title = 'Student Dashboard' }) {
  const { settings } = useDashboard();
  return <header className="header">
    <div className="header-left"><h1 className="header-title">{title}</h1><p className="header-welcome">Welcome back, {settings.adminName || 'Administrator'}</p></div>
    <div className="header-right">
      <div className="session-badge"><span className="session-icon">📅</span><span className="session-label">Session:</span><strong className="session-value">{settings.session || 'Fall 2026'}</strong></div>
      <div className="admin-profile"><div className="profile-avatar">{(settings.adminName || 'AD').split(' ').map(part=>part[0]).join('').slice(0,2).toUpperCase()}</div><div className="profile-details"><span className="profile-name">{settings.adminName || 'Administrator'}</span><span className="profile-role">Academic Affairs</span></div></div>
    </div>
  </header>;
}
export default Header;
