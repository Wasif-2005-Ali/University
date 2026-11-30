import StudentTable from '../components/StudentTable';
import './StudentsPage.css';

function StudentsPage(props) {
  return (
    <div className="students-page">
      <StudentTable {...props} />
    </div>
  );
}

export default StudentsPage;
