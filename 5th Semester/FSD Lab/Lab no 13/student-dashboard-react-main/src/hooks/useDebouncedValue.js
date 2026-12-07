import { useEffect, useState } from 'react';

// useDebouncedValue — Debouncing (Lab 13, Requirement 8).
//
// Returns a version of `value` that only updates after `delay` ms have
// passed without the value changing. Typing in the student search box
// updates the input instantly (controlled input), but the expensive
// filtering only runs once the user pauses typing — instead of on every
// keystroke.
//
//   const debouncedSearchTerm = useDebouncedValue(searchTerm, 300);
export function useDebouncedValue(value, delay = 300) {
  const [debouncedValue, setDebouncedValue] = useState(value);

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedValue(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);

  return debouncedValue;
}
