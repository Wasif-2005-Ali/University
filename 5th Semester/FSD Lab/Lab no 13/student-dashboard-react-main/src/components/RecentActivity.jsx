// RecentActivity.jsx — live activity log for the admin dashboard.
//
// Renders the activity items passed from App.jsx: the three seed entries
// plus every admin action recorded since (student added/deleted, import,
// export, course changes, settings saved). The log is persisted in
// localStorage, so it survives a page refresh.
function RecentActivity({ items = [] }) {
  return (
    <div className="activity-container">
      <div className="activity-header-bar">
        <h2 className="activity-title">Recent Activity</h2>
        <span className="activity-count-badge">{items.length} Updates</span>
      </div>

      <div className="activity-list">
        {items.map((item) => (
          <div className="activity-item" key={item.id}>
            <div className={`activity-dot dot-${item.tone || 'blue'}`}></div>
            <div className="activity-body">
              <p className="activity-text">
                <strong>{item.title}</strong> {item.detail}
              </p>
              <span className="activity-timestamp">{item.time}</span>
            </div>
          </div>
        ))}
        {items.length === 0 && (
          <p className="activity-text">No activity yet. Add a student, import data or change a setting to see it here.</p>
        )}
      </div>
    </div>
  );
}

export default RecentActivity;
