import type { ComponentType } from "react";

export type Panel = ComponentType<{ workspaceSlug: string }>;
export type Feature = { id: string; slug: string };
export type Access = { role: "owner" | "admin" | "member" | "denied"; features: Feature[] };
type Importer = () => Promise<Record<string, unknown>>;

export function discoverPanels(files: Record<string, Importer>) {
  const loaders = new Map<string, () => Promise<{ default: Panel }>>();
  for (const [file, load] of Object.entries(files)) {
    const match = /^\.\/f(0[1-9]|[1-7][0-9]|80)_[a-z0-9_]+\.tsx$/.exec(file);
    if (!match) throw new Error("Invalid feature filename " + file);
    const id = "R40-F" + match[1];
    if (loaders.has(id)) throw new Error("Duplicate panel for " + id);
    loaders.set(id, async () => {
      const module = await load();
      const panel = module["R40F" + match[1] + "Panel"];
      if (module.FEATURE_ID !== id || typeof panel !== "function") throw new Error("Invalid panel contract for " + id);
      return { default: panel as Panel };
    });
  }
  return loaders;
}

export function readCatalog(data: unknown, slug: string, panels: ReadonlyMap<string, unknown>): Access {
  if (
    !data ||
    typeof data !== "object" ||
    !("workspace" in data) ||
    data.workspace !== slug ||
    !("role" in data) ||
    (data.role !== "owner" && data.role !== "admin" && data.role !== "member") ||
    !("features" in data) ||
    !Array.isArray(data.features)
  ) {
    throw new Error("Invalid workspace scope");
  }
  const seen = new Set<string>();
  const features: Feature[] = [];
  for (const feature of data.features) {
    if (
      typeof feature?.id !== "string" ||
      !/^R40-F(0[1-9]|[1-7][0-9]|80)$/.test(feature.id) ||
      seen.has(feature.id) ||
      typeof feature.slug !== "string" ||
      !/^[a-z0-9-]+$/.test(feature.slug)
    ) {
      throw new Error("Invalid feature declaration");
    }
    seen.add(feature.id);
    if (panels.has(feature.id)) features.push({ id: feature.id, slug: feature.slug });
  }
  return { role: data.role, features };
}
