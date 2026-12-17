import { createPath, parsePath } from "react-router";

export type RouteQuery = Record<string, string | string[] | undefined>;
type Destination = string | { pathname: string; query?: RouteQuery };

// Keep the file pattern available for tab selection and building peek-panel links.
export function pagePath(file: string) {
  const pattern = file.replace(/^\.\/pages/, "").replace(/\.tsx$/, "").replace(/\/index$/, "") || "/";
  return { pattern, path: pattern.replace(/\[(\w+)\]/g, ":$1") };
}

export function routeQuery(search: string, params: Record<string, string | undefined>): RouteQuery {
  const values = new URLSearchParams(search);
  const query: RouteQuery = Object.create(null);
  for (const key of new Set(values.keys())) {
    const entries = values.getAll(key);
    query[key] = entries.length === 1 ? entries[0] : entries;
  }
  // Route slugs always win over search parameters with the same name.
  return Object.assign(query, params);
}

export function setQueryParam(asPath: string, key: string, value: string) {
  const parts = parsePath(asPath);
  const search = new URLSearchParams(parts.search);
  search.set(key, value);
  return createPath({ ...parts, search: search.toString() });
}

export function destination(target: Destination) {
  if (typeof target === "string") {
    // A login return path can come from the URL. Never turn it into an external navigation.
    return /^\/(?![\\/])/.test(target) && !/[\x00-\x1f\\]/.test(target) ? target : "/";
  }
  const search = new URLSearchParams();
  const query = { ...target.query };
  const path = target.pathname.replace(/\[(\w+)\]/g, (_, key) => {
    const value = query[key];
    delete query[key];
    if (typeof value !== "string") throw new Error("Missing path parameter " + key);
    return encodeURIComponent(value);
  });
  for (const [key, value] of Object.entries(query)) {
    if (value == null) continue;
    for (const item of Array.isArray(value) ? value : [value]) search.append(key, item);
  }
  return destination(path + (search.size ? "?" + search.toString() : ""));
}
