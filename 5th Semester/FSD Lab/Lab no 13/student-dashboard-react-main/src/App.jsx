import { lazy, Suspense, useCallback, useEffect, useMemo, useReducer, useState } from 'react';
import Sidebar from './components/Sidebar';
import Header from './components/Header';
import SummaryCards from './components/SummaryCards';
import RecentActivity from './components/RecentActivity';
import { DashboardProvider } from './context/DashboardContext';
import { useLocalStorage } from './hooks/useLocalStorage';
import { useDebouncedValue } from './hooks/useDebouncedValue';
import { departmentOptions, initialStudents, newStudentDefaults, summaryCardData } from './data/dashboardData';
import './App.css';

// Code Splitting & Lazy Loading (Lab 13, Requirement 8): pages and the
// chart bundle (Recharts) are loaded on demand, so the first load only
// downloads the code the dashboard itself needs. Each lazy component is
// wrapped in <Suspense> with a loading fallback where it is used.
const StudentsPage = lazy(() => import('./pages/StudentsPage'));
const CoursesPage = lazy(() => import('./pages/CoursesPage'));
const SettingsPage = lazy(() => import('./pages/SettingsPage'));
const DepartmentCharts = lazy(() => import('./components/DepartmentCharts'));
const AttendancePanel = lazy(() => import('./components/SectionPanel').then((m) => ({ default: m.AttendancePanel })));

const initialCourses = [
  { id: 1, code: 'CS-301', title: 'Full Stack Development', instructor: 'Mr. Fahad Qasim', credits: '3', status: 'Active' },
  { id: 2, code: 'CS-302', title: 'Database Systems', instructor: 'Dr. Ahmed', credits: '3', status: 'Active' },
  { id: 3, code: 'CS-303', title: 'Software Engineering', instructor: 'Ms. Sana', credits: '4', status: 'Active' },
  { id: 4, code: 'CS-304', title: 'Computer Networks', instructor: 'Mr. Bilal', credits: '3', status: 'Inactive' },
];
const defaultSettings = { portalName: 'CampusHub', adminName: 'Administrator', session: 'Fall 2026', email: 'admin@campushub.edu' };
const initialActivity = [
  { id: 1, tone: 'emerald', title: 'Sara Ahmed (CS-102)', detail: 'course registration for Fall 2026 was approved.', time: '15 minutes ago' },
  { id: 2, tone: 'blue', title: 'Midterm Examination Schedule', detail: 'published for Computer Science & Software Engineering departments.', time: '2 hours ago' },
  { id: 3, tone: 'amber', title: 'Bilal Hassan (IT-105)', detail: 'submitted a leave application for medical leave.', time: 'Yesterday at 4:30 PM' },
];
const readStored = (key, fallback) => { try { const value = localStorage.getItem(key); return value ? JSON.parse(value) : fallback; } catch { return fallback; } };

// useReducer — the student list is updated through actions instead of direct
// setState calls, so every change to the list goes through one place:
//   dispatchStudents({ type: 'ADD_STUDENT', student })
//   dispatchStudents({ type: 'DELETE_STUDENT', id })
//   dispatchStudents({ type: 'IMPORT_STUDENTS', students })
function studentsReducer(state, action) {
  switch (action.type) {
    case 'ADD_STUDENT':
      return [...state, action.student];
    case 'IMPORT_STUDENTS':
      return [...state, ...action.students];
    case 'DELETE_STUDENT':
      return state.filter((student) => student.id !== action.id);
    default:
      return state;
  }
}

function App() {
  // useReducer for the student list (lazy init: load the saved list once).
  const [students, dispatchStudents] = useReducer(
    studentsReducer,
    undefined,
    () => readStored('campushub-students', initialStudents),
  );
  // useEffect: persist the student list whenever the reducer changes it.
  useEffect(() => {
    try { localStorage.setItem('campushub-students', JSON.stringify(students)); } catch { /* storage unavailable */ }
  }, [students]);

  // Custom Hook useLocalStorage: like useState, but persisted to localStorage.
  const [courses, setCourses] = useLocalStorage('campushub-courses', initialCourses);
  const [attendance, setAttendance] = useLocalStorage('campushub-attendance', {});
  const [settings, setSettings] = useLocalStorage('campushub-settings', defaultSettings);
  const [isOnline, setIsOnline] = useLocalStorage('campushub-online', true);
  // Activity log: admin actions are recorded here and shown in Recent Activity.
  const [activity, setActivity] = useLocalStorage('campushub-activity', initialActivity);

  const [activePage, setActivePage] = useState('dashboard');
  const [isAddFormVisible, setIsAddFormVisible] = useState(false);
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [newStudent, setNewStudent] = useState(newStudentDefaults);
  const [formError, setFormError] = useState('');
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedDepartment, setSelectedDepartment] = useState('All');

  // Debouncing: the list filters on the debounced search term, so filtering
  // runs once the user pauses typing instead of on every keystroke.
  const debouncedSearchTerm = useDebouncedValue(searchTerm, 300);

  const logActivity = useCallback((title, detail, tone = 'blue') => {
    setActivity((current) => [
      { id: Date.now(), title, detail, tone, time: 'Just now' },
      ...current,
    ].slice(0, 12));
  }, [setActivity]);

  // useMemo: the department list only changes when the students change.
  const departments = useMemo(
    () => [...new Set(students.map((student) => student.department))],
    [students],
  );

  // useMemo: attendance statistics, derived from the attendance state.
  const attendanceStats = useMemo(() => {
    const records = Object.values(attendance);
    const marked = records.filter((status) => status === 'Present' || status === 'Absent');
    const present = marked.filter((status) => status === 'Present').length;
    return {
      markedCount: marked.length,
      average: marked.length > 0 ? `${Math.round((present / marked.length) * 100)}%` : '—',
    };
  }, [attendance]);

  // useMemo: summary cards are rebuilt only when their inputs change.
  const summaryCards = useMemo(() => summaryCardData.map((card) => {
    if (card.id === 'totalStudents') return { ...card, value: students.length };
    if (card.id === 'activeCourses') return { ...card, value: courses.filter((course) => course.status === 'Active').length };
    if (card.id === 'departments') return { ...card, value: departments.length };
    if (card.id === 'attendance') return {
      ...card,
      value: attendanceStats.average,
      description: attendanceStats.markedCount > 0
        ? `Based on ${attendanceStats.markedCount} marked record${attendanceStats.markedCount === 1 ? '' : 's'}`
        : 'No attendance marked yet',
    };
    return card;
  }), [students, courses, departments, attendanceStats]);

  // useMemo: the filtered list is recalculated only when its inputs change,
  // and it uses the debounced search term (see useDebouncedValue above).
  const filteredStudents = useMemo(() => students.filter((student) => {
    const query = debouncedSearchTerm.toLowerCase();
    const matchesSearch = student.name.toLowerCase().includes(query) || student.rollNumber.toLowerCase().includes(query);
    const matchesDepartment = selectedDepartment === 'All' || student.department === selectedDepartment;
    return matchesSearch && matchesDepartment;
  }), [students, debouncedSearchTerm, selectedDepartment]);

  // useCallback: stable handler references, so memoised children (StudentRow)
  // do not re-render just because the parent re-rendered.
  const handleDeleteStudent = useCallback((id) => {
    const removed = students.find((student) => student.id === id);
    dispatchStudents({ type: 'DELETE_STUDENT', id });
    if (removed) logActivity(`${removed.name} (${removed.rollNumber})`, 'was removed from the student list.', 'amber');
  }, [students, logActivity]);
  const handleNewStudentChange = useCallback((event) => {
    const { name, value } = event.target;
    setNewStudent((current) => ({ ...current, [name]: value }));
  }, []);
  const toggleSidebar = useCallback(
    () => setIsSidebarCollapsed((value) => !value),
    [],
  );
  const toggleSystem = useCallback(
    () => setIsOnline((value) => !value),
    [],
  );
  const toggleAddForm = useCallback(() => {
    setFormError('');
    setIsAddFormVisible((value) => !value);
  }, []);
  const handleAddCourse = useCallback((course) => {
    setCourses((current) => [...current, course]);
    logActivity(`${course.code} — ${course.title}`, 'was added to the course catalogue.', 'emerald');
  }, [logActivity]);
  const handleDeleteCourse = useCallback((id) => {
    const removed = courses.find((course) => course.id === id);
    setCourses((current) => current.filter((course) => course.id !== id));
    if (removed) logActivity(`${removed.code} — ${removed.title}`, 'was removed from the course catalogue.', 'amber');
  }, [courses, logActivity]);
  const handleUpdateCourse = useCallback((id) => {
    const course = courses.find((c) => c.id === id);
    setCourses((current) => current.map((c) => (c.id === id ? { ...c, status: c.status === 'Active' ? 'Inactive' : 'Active' } : c)));
    if (course) logActivity(`${course.code} — ${course.title}`, `was set to ${course.status === 'Active' ? 'Inactive' : 'Active'}.`, 'blue');
  }, [courses, logActivity]);
  const handleMarkAttendance = useCallback(
    (date, studentId, status) => setAttendance((current) => ({ ...current, [`${date}-${studentId}`]: status })),
    [],
  );
  const handleUpdateSettings = useCallback((next) => {
    setSettings(next);
    logActivity('Portal settings updated', 'by the administrator.', 'blue');
  }, [logActivity]);

  // Import: only genuinely new roll numbers are added; the toolbar reports
  // how many rows were imported and how many were duplicates/invalid.
  const handleImportStudents = useCallback((imported) => {
    const fresh = imported.filter(
      (s) => !students.some((existing) => existing.rollNumber.toLowerCase() === s.rollNumber.toLowerCase()),
    );
    if (fresh.length > 0) {
      dispatchStudents({ type: 'IMPORT_STUDENTS', students: fresh });
      logActivity(`${fresh.length} student${fresh.length === 1 ? '' : 's'} imported`, 'from a CSV / JSON file.', 'emerald');
    }
    return fresh.length;
  }, [students, logActivity]);
  const handleExported = useCallback((kind) => {
    logActivity('Student list exported', `as ${kind.toUpperCase()}.`, 'blue');
  }, [logActivity]);

  const handleAddStudent = useCallback((event) => {
    event.preventDefault();
    // Validate the CGPA the user entered (blank means "not graded yet" -> 0.00).
    const rawGpa = newStudent.gpa === '' || newStudent.gpa == null ? '0.00' : String(newStudent.gpa).trim();
    const gpaValue = parseFloat(rawGpa);
    if (Number.isNaN(gpaValue) || gpaValue < 0 || gpaValue > 4) {
      setFormError('CGPA must be a number between 0.00 and 4.00.');
      return;
    }
    // Roll numbers must be unique (case-insensitive).
    const rollNumber = newStudent.rollNumber.trim();
    if (students.some((student) => student.rollNumber.toLowerCase() === rollNumber.toLowerCase())) {
      setFormError(`Roll number "${rollNumber}" is already registered. Please use a different roll number.`);
      return;
    }
    setFormError('');
    const student = {
      ...newStudent,
      name: newStudent.name.trim(),
      rollNumber,
      email: newStudent.email.trim(),
      gpa: gpaValue.toFixed(2),
      id: Date.now(),
      status: 'Active',
    };
    dispatchStudents({ type: 'ADD_STUDENT', student });
    logActivity(`${student.name} (${student.rollNumber})`, 'was added to the student list.', 'emerald');
    setNewStudent(newStudentDefaults);
    setIsAddFormVisible(false);
  }, [newStudent, students, logActivity]);

  // useMemo: the context value keeps a stable identity, so context consumers
  // (Header, Sidebar, Settings page) only re-render when settings or the
  // online status actually change.
  const dashboardContextValue = useMemo(() => ({
    settings,
    updateSettings: handleUpdateSettings,
    isOnline,
    toggleSystem,
  }), [settings, isOnline, toggleSystem, handleUpdateSettings]);

  const studentPageProps = {
    students: filteredStudents,
    departmentOptions,
    searchTerm,
    onSearchChange: setSearchTerm,
    selectedDepartment,
    onDepartmentChange: setSelectedDepartment,
    isAddFormVisible,
    onToggleAddForm: toggleAddForm,
    newStudent,
    formError,
    onNewStudentChange: handleNewStudentChange,
    onAddStudent: handleAddStudent,
    onDeleteStudent: handleDeleteStudent,
    onImportStudents: handleImportStudents,
    onExported: handleExported,
    allStudents: students,
  };

  const pageTitles = { dashboard: 'Student Dashboard', students: 'Students', courses: 'Courses', attendance: 'Attendance', settings: 'Settings' };
  return (
    <DashboardProvider value={dashboardContextValue}>
      <div className={`dashboard-layout ${isSidebarCollapsed ? 'sidebar-collapsed' : ''}`}>
        <Sidebar isCollapsed={isSidebarCollapsed} onToggle={toggleSidebar} activePage={activePage} onNavigate={setActivePage} />
        <div className="main-wrapper">
          <Header title={pageTitles[activePage]} />
          <main className="dashboard-content">
            {activePage === 'dashboard' && <>
              <SummaryCards cards={summaryCards} />
              <Suspense fallback={<div className="loading-fallback">Loading charts…</div>}>
                <DepartmentCharts students={students} />
              </Suspense>
              <div className="content-grid">
                <Suspense fallback={<div className="loading-fallback">Loading students…</div>}>
                  <StudentsPage {...studentPageProps} />
                </Suspense>
                <RecentActivity items={activity} />
              </div>
            </>}
            {activePage === 'students' && (
              <Suspense fallback={<div className="loading-fallback">Loading students…</div>}>
                <StudentsPage {...studentPageProps} />
              </Suspense>
            )}
            {activePage === 'courses' && (
              <Suspense fallback={<div className="loading-fallback">Loading courses…</div>}>
                <CoursesPage courses={courses} onAddCourse={handleAddCourse} onDeleteCourse={handleDeleteCourse} onUpdateCourse={handleUpdateCourse} />
              </Suspense>
            )}
            {activePage === 'attendance' && (
              <Suspense fallback={<div className="loading-fallback">Loading attendance…</div>}>
                <AttendancePanel students={students} attendance={attendance} onMarkAttendance={handleMarkAttendance} />
              </Suspense>
            )}
            {activePage === 'settings' && (
              <Suspense fallback={<div className="loading-fallback">Loading settings…</div>}>
                <SettingsPage />
              </Suspense>
            )}
          </main>
        </div>
      </div>
    </DashboardProvider>
  );
}
export default App;
