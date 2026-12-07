# CampusHub — Admin Panel

**Full Stack Development (CS-301L) — Lab 13: Responsive Admin Dashboard (React)**
Air University, Aerospace & Aviation Campus Kamra · Fall 2026

A responsive React + Vite admin panel for managing student records: browse
students, search by name or roll number, filter by department, add and
delete students, manage courses and attendance — with live **Recharts**
data visualization, **CSV / JSON / PDF import and export**, a live
**activity log**, and performance optimizations (lazy loading, debounced
search, data caching). All data is stored in the browser (`localStorage`),
so no backend or database is needed (backend integration is not required
for this lab).

## Features

- **Dashboard Overview** — summary cards (Total Students, Active Courses,
  Average Attendance, Departments) calculated live from the current data.
- **Data Visualization (Recharts)** — Average CGPA by Department (bar
  chart), Students by Department (donut chart), and Average CGPA Trend by
  Semester (area chart). All update automatically when students are added
  or removed.
- **Data Import & Export** — export the student list as CSV, JSON or a PDF
  report (jsPDF + autotable); import students from a CSV or JSON file with
  row-by-row validation (invalid rows and duplicate roll numbers are
  reported, not silently dropped).
- **Student Search** — case-insensitive search by name or roll number,
  **debounced (300 ms)** so filtering runs when you pause typing, not on
  every keystroke; "No matching students found" message when empty.
- **Department Filtering** — "All Departments" plus one option per
  department; works together with search.
- **Add / Delete Students** — add form with name, roll number, department,
  semester, email and CGPA (validated 0.00–4.00); duplicate roll numbers
  are rejected. Delete removes a student from every view at once.
- **Activity Log** — every admin action (add/delete student, import,
  export, course change, settings save) is recorded and shown in Recent
  Activity, persisted across refreshes.
- **Sidebar** — collapsible, controlled from the parent through props.
- **Courses, Attendance, Settings pages** — course management, daily
  attendance marking (feeds the Average Attendance card), and portal
  settings. All state persists in `localStorage`.
- **Responsive** — sidebar becomes a top bar and grids collapse to one
  column on small screens (breakpoints at 1120 / 900 / 768 / 600 px).

## Tech Stack

| Layer | Technology |
|---|---|
| UI | React 19 (functional components, Hooks) |
| Build | Vite 6 + @vitejs/plugin-react |
| Styling | Plain CSS with variables (no CSS framework) |
| Charts | Recharts 3 (bar, donut, area) |
| PDF export | jsPDF 4 + jspdf-autotable 5 |
| Storage | Browser `localStorage` + in-memory TTL cache (`utils/cache.js`) |

## Performance Optimizations (Lab 13, Requirement 8)

| Technique | Where | How |
|---|---|---|
| Code Splitting & Lazy Loading | `App.jsx` | `React.lazy` + `<Suspense>` for Students, Courses, Attendance, Settings pages and the Recharts bundle |
| Code Cleaning & Organization | `src/` | `components/`, `pages/`, `hooks/`, `context/`, `utils/`, `data/`; dead code removed (old SVG chart deleted) |
| Debouncing | `hooks/useDebouncedValue.js` | Search filters on the debounced term (300 ms) |
| Data Caching | `utils/cache.js` | TTL cache: semester trend data + export output cached and reused |
| Memoization | `App.jsx`, `DepartmentCharts.jsx` | `useMemo` (filtered list, cards, chart data), `useCallback` (stable handlers), `memo` (StudentRow) |

## Project Structure

```
student-dashboard-react-main/
├── index.html
├── package.json
├── vite.config.js
├── public/
│   └── favicon.svg
└── src/
    ├── main.jsx                  # React entry point
    ├── App.jsx                   # Parent: state, reducer, memos, callbacks, provider, lazy pages
    ├── App.css
    ├── index.css                 # Global styles + CSS variables
    ├── components/
    │   ├── Sidebar.jsx           # Collapsible nav
    │   ├── Header.jsx            # Reads settings from context
    │   ├── SummaryCards.jsx      # Reusable SummaryCard (cards array prop)
    │   ├── DepartmentCharts.jsx  # Recharts: bar + donut + trend area chart
    │   ├── DepartmentCharts.css
    │   ├── DepartmentGpaChart.css # Shared chart panel styles
    │   ├── StudentTable.jsx      # Search, filter, add form, memo rows
    │   ├── ImportExportBar.jsx   # CSV / JSON / PDF export + CSV / JSON import
    │   ├── RecentActivity.jsx    # Live activity log (items prop)
    │   └── SectionPanel.jsx      # Attendance panel
    ├── pages/
    │   ├── StudentsPage.jsx
    │   ├── CoursesPage.jsx
    │   └── SettingsPage.jsx
    ├── context/
    │   └── DashboardContext.jsx  # useContext: settings + online status
    ├── hooks/
    │   ├── useLocalStorage.js    # Custom Hook: useState + localStorage
    │   └── useDebouncedValue.js  # Debounce Hook (300 ms search)
    ├── utils/
    │   ├── cache.js              # TTL data cache + fetchWithCache
    │   └── exportImport.js       # CSV/JSON/PDF export, CSV/JSON import + validation
    └── data/
        ├── dashboardData.js      # Initial students, departments, summary cards
        └── trendData.js          # Per-semester trend data (loaded via cache)
```

## React Hooks Used (Labs 12–13)

| Hook | Where | Purpose |
|---|---|---|
| `useState` | `App.jsx`, `SettingsPage.jsx`, `SectionPanel.jsx` | UI + form state: page, sidebar, search, filter, form drafts |
| `useEffect` | `App.jsx` (students persistence), `StudentTable.jsx` (auto-focus), `DepartmentCharts.jsx` (trend load) | Side effects: saving to localStorage, focusing an input, cached fetch |
| `useReducer` | `App.jsx` (`studentsReducer`) | Student list via `ADD_STUDENT` / `IMPORT_STUDENTS` / `DELETE_STUDENT` |
| `useContext` | `context/DashboardContext.jsx` + `useDashboard()` | Shares portal settings + online status with Header, Sidebar, Settings |
| `useRef` | `StudentTable.jsx` (`nameInputRef`), `ImportExportBar.jsx` (file input) | Direct DOM access: focus Name field, open hidden file picker |
| `useMemo` | `App.jsx`, `DepartmentCharts.jsx` | Filtered list, summary cards, chart data, context value, trend |
| `useCallback` | `App.jsx` | Stable handler references so `memo`ised rows skip needless re-renders |
| `useLocalStorage` (custom) | `hooks/useLocalStorage.js` | `useState` + `localStorage` persistence in one reusable Hook |
| `useDebouncedValue` (custom) | `hooks/useDebouncedValue.js` | Debounced search term (300 ms) |
| `lazy` + `Suspense` | `App.jsx` | Code splitting: pages + Recharts bundle load on demand |
| `memo` | `StudentTable.jsx` (`StudentRow`) | Skips re-rendering a row when its own props have not changed |

## How Props & State Flow (Week 11 concepts)

- **State lives in `App.jsx`** (`useState`): `students`, `courses`,
  `attendance`, `settings`, `searchTerm`, `selectedDepartment`,
  `isSidebarCollapsed`, `newStudent`, `isAddFormVisible`.
- **Data flows down as props**: `App` passes `students` to the chart and
  the table, `cards` to `SummaryCards`, `isCollapsed` to `Sidebar`.
- **Functions travel down as props too**: `onDeleteStudent`,
  `onAddStudent`, `onSearchChange`, `onDepartmentChange`, `onToggle` —
  children call them, the parent owns the data.
- **Derived values are calculated, not stored** (Manual §7.9): total
  students, department count, filtered list, average attendance and the
  per-department CGPA averages are all computed from state on every render.

## Setup & Run

Requirements: Node.js 18+ and npm.

```bash
npm install     # install dependencies
npm run dev     # start the Vite dev server (usually http://localhost:5173)
npm run build   # production build into dist/
npm run preview # preview the production build
```

Do not open `index.html` directly in the browser — always run through the
Vite development server (see Lab Manual §8).

## Demo Data

The dashboard starts with 6 students across 4 departments (Computer
Science, Software Engineering, Artificial Intelligence, Information
Technology). Any change you make (add/delete student, mark attendance) is
saved in `localStorage` and survives a page refresh. To reset to the demo
data, clear the site data for `localhost:5173` in the browser.

## Import / Export Format

Exported CSV uses the header `Roll No.,Name,Department,Semester,Email,CGPA,Status`.
The same format is accepted on import, as is a JSON array of student
objects with the same fields. Imported rows are validated: a row needs a
name and roll number, a known department, a valid email (if given) and a
CGPA between 0.00 and 4.00; rows that fail are reported and skipped, and
roll numbers that already exist are skipped as duplicates.

## Documentation

Full project documentation with screenshots is in
`FSD_Lab_13_Documentation.docx` (delivered with this project).
