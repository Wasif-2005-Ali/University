import { useState } from 'react';
import './CoursesPage.css';

const emptyCourse = { code: '', title: '', instructor: '', credits: '3' };

function CoursesPage({ courses, onAddCourse, onDeleteCourse, onUpdateCourse }) {
  const [form, setForm] = useState(emptyCourse);

  const handleSubmit = (event) => {
    event.preventDefault();
    onAddCourse({ ...form, id: Date.now(), status: 'Active' });
    setForm(emptyCourse);
  };

  const handleChange = (event) => {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  };

  return (
    <section className="management-panel courses-page">
      <div className="panel-heading">
        <div>
          <h2>Courses</h2>
          <p>Manage course catalogue, instructors and course status.</p>
        </div>
        <span className="panel-count">{courses.length} courses</span>
      </div>

      <form className="inline-form course-form" onSubmit={handleSubmit}>
        <input
          aria-label="Course code"
          name="code"
          placeholder="Course code (e.g. CS-301)"
          value={form.code}
          onChange={handleChange}
          required
        />
        <input
          aria-label="Course title"
          name="title"
          placeholder="Course title"
          value={form.title}
          onChange={handleChange}
          required
        />
        <input
          aria-label="Instructor"
          name="instructor"
          placeholder="Instructor"
          value={form.instructor}
          onChange={handleChange}
          required
        />
        <select aria-label="Credit hours" name="credits" value={form.credits} onChange={handleChange}>
          <option value="2">2 credits</option>
          <option value="3">3 credits</option>
          <option value="4">4 credits</option>
        </select>
        <button className="btn-submit" type="submit">Add Course</button>
      </form>

      <div className="responsive-table">
        <table className="student-table">
          <thead>
            <tr>
              <th>Code</th>
              <th>Course</th>
              <th>Instructor</th>
              <th>Credits</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {courses.map((course) => (
              <tr key={course.id}>
                <td className="roll-no">{course.code}</td>
                <td className="student-name">{course.title}</td>
                <td>{course.instructor}</td>
                <td>{course.credits}</td>
                <td><span className={`badge badge-${course.status.toLowerCase()}`}>{course.status}</span></td>
                <td className="action-buttons">
                  <button className="btn-small" onClick={() => onUpdateCourse(course.id)}>
                    {course.status === 'Active' ? 'Deactivate' : 'Activate'}
                  </button>
                  <button className="btn-delete" onClick={() => onDeleteCourse(course.id)}>Delete</button>
                </td>
              </tr>
            ))}
            {courses.length === 0 && (
              <tr><td colSpan="6" className="empty-state">No courses added yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export default CoursesPage;
