// cache.js — Data Caching (Lab 13, Requirement 8).
//
// A tiny in-memory cache with a time-to-live (TTL). Values that are
// expensive to produce — or fetched from a remote source — are stored here
// so repeat visits reuse them instead of re-running the work.
//
//   const trend = await fetchWithCache('semester-trend', loadSemesterTrend);
//
// In this app the cache serves the semester-trend loader used by the
// dashboard charts: the first visit "fetches" the data (simulated 150 ms
// delay), later visits within the TTL read it instantly from the cache.
// The same store also backs export caching in exportImport.js.

const store = new Map();

export function cacheGet(key) {
  const entry = store.get(key);
  if (!entry) return undefined;
  if (Date.now() > entry.expiresAt) {
    store.delete(key);
    return undefined;
  }
  return entry.value;
}

export function cacheSet(key, value, ttlMs = 5 * 60 * 1000) {
  store.set(key, { value, expiresAt: Date.now() + ttlMs });
}

export function cacheClear(key) {
  if (key) store.delete(key);
  else store.clear();
}

// Returns a promise of the cached value when present, otherwise runs the
// loader once, caches its result and returns it.
export function fetchWithCache(key, loader, ttlMs) {
  const hit = cacheGet(key);
  if (hit !== undefined) return Promise.resolve(hit);
  return loader().then((value) => {
    cacheSet(key, value, ttlMs);
    return value;
  });
}
