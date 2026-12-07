import { useState } from 'react';
import { useDashboard } from '../context/DashboardContext';
import './SettingsPage.css';

// Settings page reads AND writes the shared portal settings through context
// (useDashboard): the form is local useState, but saving calls the shared
// updateSettings from the DashboardProvider, so the Header and Sidebar
// update immediately — no props are passed to this page at all.
function SettingsPage() {
  const { settings, updateSettings, isOnline, toggleSystem } = useDashboard();
  const [form, setForm] = useState(settings);

  const update = (key, value) => {
    setForm((current) => ({ ...current, [key]: value }));
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    updateSettings(form);
  };

  return (
    <section className="management-panel settings-page">
      <div className="panel-heading">
        <div>
          <h2>Settings</h2>
          <p>Update portal details and system preferences.</p>
        </div>
      </div>

      <form className="settings-form" onSubmit={handleSubmit}>
        <h3>Portal information</h3>
        <label>
          Institution / portal name
          <input value={form.portalName} onChange={(event) => update('portalName', event.target.value)} required />
        </label>
        <label>
          Administrator name
          <input value={form.adminName} onChange={(event) => update('adminName', event.target.value)} required />
        </label>
        <label>
          Academic session
          <input value={form.session} onChange={(event) => update('session', event.target.value)} required />
        </label>
        <label>
          Contact email
          <input type="email" value={form.email} onChange={(event) => update('email', event.target.value)} required />
        </label>
        <div className="settings-status">
          <div>
            <strong>System availability</strong>
            <p>The status is controlled locally from this dashboard.</p>
          </div>
          <button
            type="button"
            className={`system-toggle ${isOnline ? 'is-online' : 'is-offline'}`}
            onClick={toggleSystem}
          >
            {isOnline ? 'Set Offline' : 'Set Online'}
          </button>
        </div>
        <button type="submit" className="btn-submit">Save Settings</button>
      </form>
    </section>
  );
}

export default SettingsPage;
