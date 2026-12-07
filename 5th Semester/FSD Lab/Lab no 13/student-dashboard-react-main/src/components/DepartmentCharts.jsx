// DepartmentCharts.jsx — Data Visualization (Lab 13, Requirements 3 & 7).
//
// Three charts built with Recharts (a third-party chart library):
//   1. Average CGPA by Department — horizontal bar chart (live from students)
//   2. Students by Department — donut chart
//   3. Average CGPA Trend by Semester — area chart, loaded through the data
//      cache (utils/cache.js); the last point is the live current semester.
//
// The chart data is derived with useMemo, so it is recalculated only when
// the student list changes. The component is lazy-loaded by App.jsx.
import { useEffect, useMemo, useState } from 'react';
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  PieChart, Pie, Cell, Legend, AreaChart, Area,
} from 'recharts';
import { fetchWithCache } from '../utils/cache';
import { loadSemesterTrend } from '../data/trendData';
import './DepartmentGpaChart.css';
import './DepartmentCharts.css';

const BAR_COLORS = ['#2563eb', '#6366f1', '#059669', '#d97706', '#dc2626', '#0891b2', '#7c3aed', '#db2777'];

function DepartmentCharts({ students }) {
  // useMemo: department averages + counts, recalculated only when students change.
  const rows = useMemo(() => {
    const byDepartment = {};
    students.forEach((student) => {
      const gpa = parseFloat(student.gpa);
      if (Number.isNaN(gpa)) return;
      if (!byDepartment[student.department]) byDepartment[student.department] = [];
      byDepartment[student.department].push(gpa);
    });
    // Full precision here — rounding happens only at display time, so the
    // overall average stays exact (3.63, not 3.64 from rounded inputs).
    return Object.entries(byDepartment)
      .map(([department, gpas]) => ({
        department,
        count: gpas.length,
        average: gpas.reduce((sum, value) => sum + value, 0) / gpas.length,
      }))
      .sort((a, b) => b.average - a.average);
  }, [students]);

  const totalCount = rows.reduce((sum, row) => sum + row.count, 0);
  const overallAverage = useMemo(
    () => (totalCount > 0
      ? rows.reduce((sum, row) => sum + row.average * row.count, 0) / totalCount
      : 0),
    [rows, totalCount],
  );

  // Data Caching: the semester trend is loaded once and cached for 5 minutes;
  // revisiting the dashboard reads it from the cache instead of re-fetching.
  const [trendBase, setTrendBase] = useState(null);
  useEffect(() => {
    let alive = true;
    fetchWithCache('semester-trend', loadSemesterTrend).then((data) => {
      if (alive) setTrendBase(data);
    });
    return () => { alive = false; };
  }, []);

  // The last trend point always reflects the live current data.
  const trend = useMemo(() => {
    if (!trendBase) return null;
    return [
      ...trendBase.slice(0, -1),
      { semester: 'Fall 2026', students: totalCount, avgGpa: Number(overallAverage.toFixed(2)) },
    ];
  }, [trendBase, totalCount, overallAverage]);

  return (
    <div className="charts-stack">
      <section className="gpa-chart-panel" aria-label="Average CGPA by department">
        <div className="gpa-chart-header">
          <div>
            <h2 className="gpa-chart-title">Average CGPA by Department</h2>
            <p className="gpa-chart-subtitle">
              Live average of student CGPAs per department &mdash; updates automatically when students are added or removed.
            </p>
          </div>
          <div className="gpa-chart-overall">
            <span className="gpa-overall-value">{totalCount > 0 ? overallAverage.toFixed(2) : '—'}</span>
            <span className="gpa-overall-label">Overall average CGPA</span>
          </div>
        </div>

        {rows.length === 0 ? (
          <p className="gpa-chart-empty">
            No student CGPA data yet. Add a student with a CGPA to see department averages here.
          </p>
        ) : (
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={rows} layout="vertical" margin={{ top: 8, right: 40, bottom: 8, left: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis type="number" domain={[0, 4]} tickCount={5} tick={{ fontSize: 12 }} />
              <YAxis type="category" dataKey="department" width={160} tick={{ fontSize: 12 }} />
              <Tooltip formatter={(value, name) => [Number(value).toFixed(2), name === 'average' ? 'Average CGPA' : name]} />
              <Bar dataKey="average" radius={[0, 6, 6, 0]} barSize={26}>
                {rows.map((row, index) => (
                  <Cell key={row.department} fill={BAR_COLORS[index % BAR_COLORS.length]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        )}

        <p className="gpa-chart-footnote">
          CGPA scale 0.00 &ndash; 4.00 &bull; {totalCount} student{totalCount === 1 ? '' : 's'} included
        </p>
      </section>

      <div className="charts-grid">
        <section className="chart-card" aria-label="Students by department">
          <h2 className="chart-card-title">Students by Department</h2>
          <p className="chart-card-subtitle">Share of enrolled students per department.</p>
          {rows.length === 0 ? (
            <p className="gpa-chart-empty">No student data yet.</p>
          ) : (
            <ResponsiveContainer width="100%" height={240}>
              <PieChart>
                <Pie data={rows} dataKey="count" nameKey="department" innerRadius={55} outerRadius={85} paddingAngle={2}>
                  {rows.map((row, index) => (
                    <Cell key={row.department} fill={BAR_COLORS[index % BAR_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip formatter={(value, name) => [`${value} student${value === 1 ? '' : 's'}`, name]} />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          )}
        </section>

        <section className="chart-card" aria-label="Average CGPA trend by semester">
          <h2 className="chart-card-title">Average CGPA Trend</h2>
          <p className="chart-card-subtitle">Overall average CGPA per semester (cached data).</p>
          {trend === null ? (
            <p className="chart-loading">Loading trend data…</p>
          ) : (
            <ResponsiveContainer width="100%" height={240}>
              <AreaChart data={trend} margin={{ top: 8, right: 16, bottom: 8, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="semester" tick={{ fontSize: 11 }} />
                <YAxis domain={[3, 4]} tick={{ fontSize: 12 }} tickFormatter={(v) => v.toFixed(2)} />
                <Tooltip formatter={(value, name) => [Number(value).toFixed(2), name === 'avgGpa' ? 'Average CGPA' : name]} />
                <Area type="monotone" dataKey="avgGpa" stroke="#2563eb" fill="#bfdbfe" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </section>
      </div>
    </div>
  );
}

export default DepartmentCharts;
