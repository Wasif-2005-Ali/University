// trendData.js — Per-semester demo data for the CGPA trend chart.
//
// In a real deployment this would come from the backend API. Here it is
// loaded through the data cache (see utils/cache.js) so the dashboard
// demonstrates caching: the first load is a simulated fetch, later loads
// within the TTL come straight from the cache.
export const semesterTrend = [
  { semester: 'Fall 2024', students: 4, avgGpa: 3.41 },
  { semester: 'Spring 2025', students: 5, avgGpa: 3.52 },
  { semester: 'Fall 2025', students: 6, avgGpa: 3.58 },
  { semester: 'Spring 2026', students: 6, avgGpa: 3.61 },
  { semester: 'Fall 2026', students: 6, avgGpa: 3.63 },
];

// Simulated network fetch (150 ms delay). Replace with a real fetch() call
// when a backend exists — the cache layer in front of it stays the same.
export function loadSemesterTrend() {
  return new Promise((resolve) => {
    setTimeout(() => resolve(semesterTrend), 150);
  });
}
