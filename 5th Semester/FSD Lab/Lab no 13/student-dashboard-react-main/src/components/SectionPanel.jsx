import { useState } from 'react';

function AttendancePanel({ students, attendance, onMarkAttendance }) {
  const [date, setDate] = useState(new Date().toISOString().slice(0,10));
  const records = students.map(student=>({ ...student, status: attendance[`${date}-${student.id}`] || 'Not marked' }));
  const present = records.filter(r=>r.status==='Present').length;
  return <section className="management-panel">
    <div className="panel-heading"><div><h2>Attendance</h2><p>Record and review daily student attendance.</p></div><label className="date-control">Attendance date<input type="date" value={date} onChange={e=>setDate(e.target.value)} /></label></div>
    <div className="attendance-summary"><div><strong>{students.length}</strong><span>Total students</span></div><div><strong>{present}</strong><span>Present</span></div><div><strong>{records.filter(r=>r.status==='Absent').length}</strong><span>Absent</span></div><div><strong>{students.length-present-records.filter(r=>r.status==='Absent').length}</strong><span>Not marked</span></div></div>
    <div className="responsive-table"><table className="student-table"><thead><tr><th>Roll No.</th><th>Student</th><th>Department</th><th>Attendance</th><th>Mark status</th></tr></thead><tbody>
      {records.map(student=><tr key={student.id}><td className="roll-no">{student.rollNumber}</td><td className="student-name">{student.name}</td><td>{student.department}</td><td><span className={`badge ${student.status==='Present'?'badge-active':student.status==='Absent'?'badge-inactive':'badge-pending'}`}>{student.status}</span></td><td className="action-buttons"><button className="btn-small present-btn" onClick={()=>onMarkAttendance(date,student.id,'Present')}>Present</button><button className="btn-small absent-btn" onClick={()=>onMarkAttendance(date,student.id,'Absent')}>Absent</button></td></tr>)}
      {records.length===0 && <tr><td colSpan="5" className="empty-state">Add students before marking attendance.</td></tr>}
    </tbody></table></div>
  </section>;
}

export { AttendancePanel };
