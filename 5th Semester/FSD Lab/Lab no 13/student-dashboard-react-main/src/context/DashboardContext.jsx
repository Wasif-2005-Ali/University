import { createContext, useContext } from 'react';

// DashboardContext — React Context for data shared across the dashboard.
//
// Portal settings (name, admin, session) and the system online/offline
// status are needed by several components at different depths of the tree:
// the Header shows the admin name and session, the Sidebar shows the
// online/offline toggle, and the Settings page edits them. Passing all of
// that down through props at every level ("prop drilling") would clutter
// every intermediate component, so the App provides the values once here
// and any component reads them with the useDashboard() Hook below.
//
//   const { settings, isOnline, toggleSystem } = useDashboard();

const DashboardContext = createContext(null);

export function DashboardProvider({ value, children }) {
  return <DashboardContext.Provider value={value}>{children}</DashboardContext.Provider>;
}

export function useDashboard() {
  const context = useContext(DashboardContext);
  if (!context) {
    throw new Error('useDashboard must be used inside <DashboardProvider>.');
  }
  return context;
}
