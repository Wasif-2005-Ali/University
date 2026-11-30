import { useEffect, useState } from 'react';
import Sidebar from './components/Sidebar';
import Header from './components/Header';
import SummaryCards from './components/SummaryCards';
import RecentActivity from './components/RecentActivity';
import { AttendancePanel } from './components/SectionPanel';
import StudentsPage from './pages/StudentsPage';
import CoursesPage from './pages/CoursesPage';
import SettingsPage from './pages/SettingsPage';
import { departmentOptions, initialStudents, newStudentDefaults, summaryCardData } from './data/dashboardData';
import './App.css';

const initialCourses = [
  { id: 1, code: 'CS-301', title: 'Full Stack Development', instructor: 'Mr. Fahad Qasim', credits: '3', status: 'Active' },
  { id: 2, code: 'CS-302', title: 'Database Systems', instructor: 'Dr. Ahmed', credits: '3', status: 'Active' },
  { id: 3, code: 'CS-303', title: 'Software Engineering', instructor: 'Ms. Sana', credits: '4', status: 'Active' },
  { id: 4, code: 'CS-304', title: 'Computer Networks', instructor: 'Mr. Bilal', credits: '3', status: 'Inactive' },
];
const defaultSettings = { portalName: 'CampusHub', adminName: 'Administrator', session: 'Fall 2026', email: 'admin@campushub.edu' };
const readStored = (key, fallback) => { try { const value = localStorage.getItem(key); return value ? JSON.parse(value) : fallback; } catch { return fallback; } };

function App() {
  const [students, setStudents] = useState(() => readStored('campushub-students', initialStudents));
  const [courses, setCourses] = useState(() => readStored('campushub-courses', initialCourses));
  const [attendance, setAttendance] = useState(() => readStored('campushub-attendance', {}));
  const [settings, setSettings] = useState(() => readStored('campushub-settings', defaultSettings));
  const [isOnline, setIsOnline] = useState(() => readStored('campushub-online', true));
  const [activePage, setActivePage] = useState('dashboard');
  const [isAddFormVisible, setIsAddFormVisible] = useState(false);
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [newStudent, setNewStudent] = useState(newStudentDefaults);
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedDepartment, setSelectedDepartment] = useState('All');

  useEffect(() => { localStorage.setItem('campushub-students', JSON.stringify(students)); }, [students]);
  useEffect(() => { localStorage.setItem('campushub-courses', JSON.stringify(courses)); }, [courses]);
  useEffect(() => { localStorage.setItem('campushub-attendance', JSON.stringify(attendance)); }, [attendance]);
  useEffect(() => { localStorage.setItem('campushub-settings', JSON.stringify(settings)); }, [settings]);
  useEffect(() => { localStorage.setItem('campushub-online', JSON.stringify(isOnline)); }, [isOnline]);

  const departments = [...new Set(students.map(student => student.department))];
  const summaryCards = summaryCardData.map(card => {
    if (card.id === 'totalStudents') return { ...card, value: students.length };
    if (card.id === 'activeCourses') return { ...card, value: courses.filter(course => course.status === 'Active').length };
    if (card.id === 'departments') return { ...card, value: departments.length };
    return card;
  });
  const filteredStudents = students.filter(student => {
    const query = searchTerm.toLowerCase();
    const matchesSearch = student.name.toLowerCase().includes(query) || student.rollNumber.toLowerCase().includes(query);
    const matchesDepartment = selectedDepartment === 'All' || student.department === selectedDepartment;
    return matchesSearch && matchesDepartment;
  });

  const handleAddStudent = event => {
    event.preventDefault();
    setStudents(current => [...current, { ...newStudent, id: Date.now(), gpa: '0.00', status: 'Active' }]);
    setNewStudent(newStudentDefaults); setIsAddFormVisible(false);
  };
  const handleDeleteStudent = id => setStudents(current => current.filter(student => student.id !== id));
  const handleNewStudentChange = event => { const { name, value } = event.target; setNewStudent(current => ({ ...current, [name]: value })); };
  const handleAddCourse = course => setCourses(current => [...current, course]);
  const handleDeleteCourse = id => setCourses(current => current.filter(course => course.id !== id));
  const handleUpdateCourse = id => setCourses(current => current.map(course => course.id === id ? { ...course, status: course.status === 'Active' ? 'Inactive' : 'Active' } : course));
  const handleMarkAttendance = (date, studentId, status) => setAttendance(current => ({ ...current, [`${date}-${studentId}`]: status }));
  const studentPageProps = {
    students: filteredStudents,
    departmentOptions,
    searchTerm,
    onSearchChange: setSearchTerm,
    selectedDepartment,
    onDepartmentChange: setSelectedDepartment,
    isAddFormVisible,
    onToggleAddForm: () => setIsAddFormVisible(value => !value),
    newStudent,
    onNewStudentChange: handleNewStudentChange,
    onAddStudent: handleAddStudent,
    onDeleteStudent: handleDeleteStudent,
  };

  const pageTitles = { dashboard: 'Student Dashboard', students: 'Students', courses: 'Courses', attendance: 'Attendance', settings: 'Settings' };
  return (
    <div className={`dashboard-layout ${isSidebarCollapsed ? 'sidebar-collapsed' : ''}`}>
      <Sidebar isCollapsed={isSidebarCollapsed} onToggle={() => setIsSidebarCollapsed(value => !value)} activePage={activePage} onNavigate={setActivePage} isOnline={isOnline} onToggleSystem={() => setIsOnline(value => !value)} />
      <div className="main-wrapper">
        <Header title={pageTitles[activePage]} settings={settings} />
        <main className="dashboard-content">
          {activePage === 'dashboard' && <>
            <SummaryCards cards={summaryCards} />
            <div className="content-grid">
              <StudentsPage {...studentPageProps} />
              <RecentActivity />
            </div>
          </>}
          {activePage === 'students' && <StudentsPage {...studentPageProps} />}
          {activePage === 'courses' && <CoursesPage courses={courses} onAddCourse={handleAddCourse} onDeleteCourse={handleDeleteCourse} onUpdateCourse={handleUpdateCourse} />}
          {activePage === 'attendance' && <AttendancePanel students={students} attendance={attendance} onMarkAttendance={handleMarkAttendance} />}
          {activePage === 'settings' && <SettingsPage settings={settings} onSave={setSettings} isOnline={isOnline} onToggleSystem={() => setIsOnline(value => !value)} />}
        </main>
      </div>
    </div>
  );
}
export default App;
