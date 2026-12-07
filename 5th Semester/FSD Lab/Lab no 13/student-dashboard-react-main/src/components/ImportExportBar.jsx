// ImportExportBar.jsx — Data Import & Export (Lab 13, Requirement 4).
//
// Export the student list as CSV, JSON or a PDF report; import students
// from a CSV or JSON file. Imports are validated (see utils/exportImport.js)
// and the result is reported here: how many rows were imported, and why any
// rows were skipped.
import { useRef, useState } from 'react';
import {
  exportStudentsCsv, exportStudentsJson, exportStudentsPdf, parseStudentsFile,
} from '../utils/exportImport';
import './ImportExportBar.css';

function ImportExportBar({ students, onImportStudents, onExported }) {
  const [status, setStatus] = useState('');
  const fileInputRef = useRef(null);

  const handleExport = (kind) => {
    if (kind === 'csv') exportStudentsCsv(students);
    if (kind === 'json') exportStudentsJson(students);
    if (kind === 'pdf') exportStudentsPdf(students);
    setStatus(`Exported ${students.length} student${students.length === 1 ? '' : 's'} as ${kind.toUpperCase()}.`);
    onExported?.(kind);
  };

  const handleFileChosen = (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      const { students: imported, skipped } = parseStudentsFile(String(reader.result || ''), file.name);
      const added = onImportStudents(imported);
      const parts = [];
      if (added > 0) parts.push(`Imported ${added} student${added === 1 ? '' : 's'}`);
      if (imported.length > added) parts.push(`${imported.length - added} duplicate${imported.length - added === 1 ? '' : 's'} skipped`);
      if (skipped.length > 0) parts.push(`${skipped.length} invalid row${skipped.length === 1 ? '' : 's'} skipped (${skipped[0].reason})`);
      setStatus(parts.length > 0 ? `${parts.join(' · ')}.` : 'No students could be imported from this file.');
    };
    reader.readAsText(file);
    event.target.value = '';
  };

  return (
    <div className="ie-bar">
      <div className="ie-buttons">
        <span className="ie-label">Data:</span>
        <button type="button" className="ie-btn" onClick={() => handleExport('csv')}>Export CSV</button>
        <button type="button" className="ie-btn" onClick={() => handleExport('json')}>Export JSON</button>
        <button type="button" className="ie-btn" onClick={() => handleExport('pdf')}>Export PDF</button>
        <button type="button" className="ie-btn ie-btn-import" onClick={() => fileInputRef.current?.click()}>
          Import CSV / JSON
        </button>
        <input
          ref={fileInputRef}
          type="file"
          accept=".csv,.json"
          className="ie-file-input"
          onChange={handleFileChosen}
          aria-label="Import students from a CSV or JSON file"
        />
      </div>
      {status && <p className="ie-status" role="status">{status}</p>}
    </div>
  );
}

export default ImportExportBar;
