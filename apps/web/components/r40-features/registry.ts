import { lazy } from "react";
import useSWR from "swr";
import { API_BASE_URL } from "helpers/common.helper";

import { discoverPanels, readCatalog, type Access, type Feature } from "./catalog";

const loaders = discoverPanels(import.meta.glob<Record<string, unknown>>("./f*.tsx"));
const panels = new Map(Array.from(loaders, ([id, load]) => [id, lazy(load)] as const));

async function fetchAccess(slug: string): Promise<Access> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), 15000);
  try {
    const response = await fetch(API_BASE_URL + "/api/workspaces/" + encodeURIComponent(slug) + "/r40-hub/", {
      credentials: "include",
      cache: "no-store",
      signal: controller.signal,
    });
    if (response.status === 403 || response.status === 401) return { role: "denied", features: [] };
    if (!response.ok) throw new Error("Roadmap unavailable");
    return readCatalog(await response.json(), slug, panels);
  } finally {
    window.clearTimeout(timer);
  }
}

export function useFeatureAccess(slug: string, sidebar = false) {
  const { data, error, mutate, isLoading } = useSWR(
    slug && (!sidebar || panels.size > 0) ? ["workspace-roadmap", slug] : null,
    () => fetchAccess(slug),
    { shouldRetryOnError: false, revalidateOnMount: true }
  );
  const access = isLoading ? "loading" : error ? "error" : (data?.role ?? "loading");
  return {
    access,
    features: !error && !isLoading && data ? data.features : [],
    retry: () => void mutate(),
  };
}

export function panelFor(id: string, features: Feature[]) {
  return features.some((feature) => feature.id === id) ? panels.get(id) : undefined;
}
