import "@testing-library/jest-dom/vitest";

function createMemoryStorage(): Storage {
  const store = new Map<string, string>();
  return {
    get length() {
      return store.size;
    },
    clear() {
      store.clear();
    },
    getItem(key: string) {
      return store.has(key) ? store.get(key)! : null;
    },
    key(index: number) {
      return Array.from(store.keys())[index] ?? null;
    },
    removeItem(key: string) {
      store.delete(key);
    },
    setItem(key: string, value: string) {
      store.set(key, String(value));
    },
  };
}

// Node 25+ exposes an experimental WebStorage getter that is undefined when
// --localstorage-file is omitted; ensure jsdom always has working Storage APIs.
if (typeof window !== "undefined") {
  for (const prop of ["localStorage", "sessionStorage"] as const) {
    let valid = false;
    try {
      const candidate = window[prop];
      valid = Boolean(candidate && typeof candidate.clear === "function");
    } catch {
      valid = false;
    }
    if (!valid) {
      const polyfill = createMemoryStorage();
      Object.defineProperty(window, prop, { value: polyfill, configurable: true, writable: true });
      Object.defineProperty(globalThis, prop, { value: polyfill, configurable: true, writable: true });
    }
  }
  Object.defineProperty(window, "scrollTo", {
    value: () => {},
    configurable: true,
    writable: true,
  });
}
