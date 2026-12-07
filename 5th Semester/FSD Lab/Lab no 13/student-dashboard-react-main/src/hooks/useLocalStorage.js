import { useEffect, useState } from 'react';

// useLocalStorage — Custom Hook.
//
// Works exactly like useState, but the value is also saved to the browser's
// localStorage, and the saved value (if any) is loaded on first render.
// This replaces the five repeated "read from storage + useEffect to save"
// blocks that App.jsx used to have, with one reusable Hook.
//
//   const [courses, setCourses] = useLocalStorage('campushub-courses', initialCourses);
//
// The lazy initializer (the function passed to useState) runs only once, so
// localStorage is read a single time. The effect writes back whenever the
// value changes. The try/catch keeps the app working even if storage is
// unavailable (for example in a private-browsing mode).
export function useLocalStorage(key, initialValue) {
  const [value, setValue] = useState(() => {
    try {
      const stored = window.localStorage.getItem(key);
      return stored ? JSON.parse(stored) : initialValue;
    } catch {
      return initialValue;
    }
  });

  useEffect(() => {
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
    } catch {
      // Storage unavailable (quota, private mode) — the app keeps working in memory.
    }
  }, [key, value]);

  return [value, setValue];
}
