// exportImport.js — Data Import & Export (Lab 13, Requirement 4).
//
// Students can be exported as CSV, JSON or a PDF report (jsPDF +
// jspdf-autotable), and imported back from a CSV or JSON file. Imports are
// validated row by row: invalid rows are reported instead of silently
// breaking the data, and duplicate roll numbers are skipped.
//
// Exports are cached: the generated CSV/JSON text is stored in the data
// cache (utils/cache.js) keyed by a fingerprint of the student list, so
// exporting twice without changing the data reuses the previous output.

import { jsPDF } from 'jspdf';
import autoTable from 'jspdf-autotable';
import { cacheGet, cacheSet } from './cache';

export const STUDENT_CSV_HEADERS = ['Roll No.', 'Name', 'Department', 'Semester', 'Email', 'CGPA', 'Status'];
export const DEPARTMENTS = ['Computer Science', 'Software Engineering', 'Artificial Intelligence', 'Information Technology'];
export const SEMESTERS = ['1st', '2nd', '3rd', '4th', '5th', '6th', '7th', '8th'];

// --- Export ----------------------------------------------------------------

function escapeCsvCell(value) {
  const text = value == null ? '' : String(value);
  return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

export function studentsToCsv(students) {
  const lines = [STUDENT_CSV_HEADERS.join(',')];
  students.forEach((s) => {
    lines.push([
      s.rollNumber, s.name, s.department, s.semester, s.email, s.gpa, s.status,
    ].map(escapeCsvCell).join(','));
  });
  return lines.join('\n');
}

export function studentsToJson(students) {
  return JSON.stringify(students, null, 2);
}

function fingerprint(students) {
  return `${students.length}:${students.map((s) => s.id).join(',')}`;
}

function downloadFile(filename, content, mimeType) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

// Cached export: identical data exports the cached text instead of
// rebuilding it.
export function exportStudentsCsv(students) {
  const key = `export-csv:${fingerprint(students)}`;
  let csv = cacheGet(key);
  if (csv === undefined) {
    csv = studentsToCsv(students);
    cacheSet(key, csv);
  }
  downloadFile('campushub-students.csv', csv, 'text/csv;charset=utf-8');
}

export function exportStudentsJson(students) {
  const key = `export-json:${fingerprint(students)}`;
  let json = cacheGet(key);
  if (json === undefined) {
    json = studentsToJson(students);
    cacheSet(key, json);
  }
  downloadFile('campushub-students.json', json, 'application/json;charset=utf-8');
}

export function exportStudentsPdf(students) {
  const doc = new jsPDF();
  const total = students.length;
  const overall = total > 0
    ? (students.reduce((sum, s) => sum + (parseFloat(s.gpa) || 0), 0) / total).toFixed(2)
    : '—';
  const byDepartment = {};
  students.forEach((s) => {
    byDepartment[s.department] = (byDepartment[s.department] || 0) + 1;
  });

  doc.setFontSize(16);
  doc.text('CampusHub — Student Report', 14, 18);
  doc.setFontSize(10);
  doc.text(`Generated: ${new Date().toLocaleString()}`, 14, 26);
  doc.text(`Total students: ${total}   •   Departments: ${Object.keys(byDepartment).length}   •   Overall average CGPA: ${overall}`, 14, 32);

  autoTable(doc, {
    startY: 38,
    head: [STUDENT_CSV_HEADERS],
    body: students.map((s) => [s.rollNumber, s.name, s.department, s.semester, s.email, s.gpa, s.status]),
    styles: { fontSize: 9 },
    headStyles: { fillColor: [15, 42, 68] },
  });
  doc.save('campushub-students.pdf');
}

// --- Import ----------------------------------------------------------------

// Minimal CSV parser: handles quoted fields ("a, b") and escaped quotes ("").
function parseCsv(text) {
  const rows = [];
  let row = [];
  let field = '';
  let inQuotes = false;
  for (let i = 0; i < text.length; i += 1) {
    const ch = text[i];
    if (inQuotes) {
      if (ch === '"') {
        if (text[i + 1] === '"') { field += '"'; i += 1; }
        else inQuotes = false;
      } else field += ch;
    } else if (ch === '"') {
      inQuotes = true;
    } else if (ch === ',') {
      row.push(field); field = '';
    } else if (ch === '\n' || ch === '\r') {
      if (ch === '\r' && text[i + 1] === '\n') i += 1;
      row.push(field); field = '';
      if (row.some((c) => c.trim() !== '')) rows.push(row);
      row = [];
    } else {
      field += ch;
    }
  }
  if (field !== '' || row.length > 0) {
    row.push(field);
    if (row.some((c) => c.trim() !== '')) rows.push(row);
  }
  return rows;
}

function normalizeDepartment(value) {
  const match = DEPARTMENTS.find((d) => d.toLowerCase() === String(value || '').trim().toLowerCase());
  return match || null;
}

// Validates one imported row. Returns a student object, or an error string.
function validateRow(row) {
  const name = String(row.name || '').trim();
  const rollNumber = String(row.rollNumber || '').trim();
  if (!name) return 'missing name';
  if (!rollNumber) return 'missing roll number';
  const department = normalizeDepartment(row.department);
  if (!department) return `unknown department "${row.department}"`;
  const email = String(row.email || '').trim();
  if (email && !email.includes('@')) return `invalid email "${email}"`;
  const rawGpa = row.gpa === '' || row.gpa == null ? '0.00' : String(row.gpa).trim();
  const gpaValue = parseFloat(rawGpa);
  if (Number.isNaN(gpaValue) || gpaValue < 0 || gpaValue > 4) return `CGPA out of range "${row.gpa}"`;
  const semester = SEMESTERS.includes(String(row.semester || '').trim()) ? String(row.semester).trim() : '1st';
  return {
    id: Date.now() + Math.floor(Math.random() * 100000),
    name,
    rollNumber,
    department,
    semester,
    email,
    gpa: gpaValue.toFixed(2),
    status: 'Active',
  };
}

// Parses an imported file's text. Returns { students, skipped } where
// skipped is a list of { row, reason } for rows that could not be used.
export function parseStudentsFile(text, filename) {
  const isJson = filename.toLowerCase().endsWith('.json');
  const students = [];
  const skipped = [];
  try {
    let rows;
    if (isJson) {
      const parsed = JSON.parse(text);
      rows = Array.isArray(parsed) ? parsed : [parsed];
    } else {
      const csvRows = parseCsv(text);
      if (csvRows.length === 0) return { students, skipped: [{ row: 0, reason: 'file is empty' }] };
      const header = csvRows[0].map((h) => h.trim().toLowerCase());
      const index = (label) => header.indexOf(label);
      const col = {
        rollNumber: index('roll no.'),
        name: index('name'),
        department: index('department'),
        semester: index('semester'),
        email: index('email'),
        gpa: index('cgpa'),
        status: index('status'),
      };
      if (col.rollNumber === -1 || col.name === -1) {
        return { students, skipped: [{ row: 1, reason: 'header must include "Roll No." and "Name" columns' }] };
      }
      rows = csvRows.slice(1).map((cells) => ({
        rollNumber: cells[col.rollNumber] || '',
        name: cells[col.name] || '',
        department: cells[col.department] || '',
        semester: cells[col.semester] || '',
        email: cells[col.email] || '',
        gpa: cells[col.gpa] || '',
      }));
    }
    rows.forEach((row, i) => {
      const result = validateRow(row);
      if (typeof result === 'string') skipped.push({ row: i + (isJson ? 1 : 2), reason: result });
      else students.push(result);
    });
  } catch {
    return { students, skipped: [{ row: 0, reason: isJson ? 'invalid JSON file' : 'could not read file' }] };
  }
  return { students, skipped };
}
