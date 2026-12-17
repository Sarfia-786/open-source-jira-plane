import type { IIssueDisplayFilterOptions, IIssueFilterOptions } from "@plane/types";

export const projectFilterKeys: (keyof IIssueFilterOptions)[] = [
  "priority",
  "state",
  "state_group",
  "assignees",
  "mentions",
  "created_by",
  "labels",
  "start_date",
  "target_date",
  "cycle",
  "module",
];
export const workspaceFilterKeys: (keyof IIssueFilterOptions)[] = [...projectFilterKeys, "project", "subscriber"];

type Query = Record<string, string | string[] | undefined>;
export type FilterPreset = {
  filters: IIssueFilterOptions;
  display: Pick<IIssueDisplayFilterOptions, "type" | "sub_issue">;
  exact: boolean;
};

export function normalizeFilters(source?: IIssueFilterOptions | Query): IIssueFilterOptions {
  const result: IIssueFilterOptions = {};
  for (const key of workspaceFilterKeys) {
    const value = source?.[key];
    const items = (Array.isArray(value) ? value : [value])
      .flatMap((item) => (typeof item === "string" ? item.split(",") : []))
      .map((part) => part.trim())
      .filter((part) => part && part !== "null");
    if (items.length) result[key] = Array.from(new Set(items));
  }
  return result;
}

export function toggleFilter(current: string[] | null | undefined, value: string | string[]) {
  const values = current ?? [];
  if (Array.isArray(value)) return Array.from(new Set([...values, ...value]));
  return values.includes(value) ? values.filter((item) => item !== value) : [...values, value];
}

export function filterParams(filters?: IIssueFilterOptions) {
  return Object.fromEntries(Object.entries(normalizeFilters(filters)).map(([key, values]) => [key, values.join(",")]));
}

// Only the two display toggles that affect issue membership belong in a shared URL.
export function readPreset(query: Query): FilterPreset | undefined {
  const filters = normalizeFilters(query);
  const exact = query.filters === "1";
  const display: FilterPreset["display"] = {};
  if (query.type === "active" || query.type === "backlog") display.type = query.type;
  else if (exact || query.type === "all") display.type = null;
  if (query.sub_issue === "true" || query.sub_issue === "false") display.sub_issue = query.sub_issue === "true";
  if (!exact && !Object.keys(filters).length && !Object.keys(display).length) return undefined;
  return { filters, display, exact };
}

export const effectiveDisplay = (display?: IIssueDisplayFilterOptions) => ({
  ...display,
  sub_issue: display?.layout === "spreadsheet" ? false : display?.sub_issue ?? true,
});

export function presetLink(href: string, filters: IIssueFilterOptions, display: IIssueDisplayFilterOptions) {
  const url = new URL(href);
  for (const key of [...workspaceFilterKeys, "type", "sub_issue"]) url.searchParams.delete(key);
  url.searchParams.set("filters", "1");
  for (const [key, value] of Object.entries(filterParams(filters))) url.searchParams.set(key, value);
  if (display.type) url.searchParams.set("type", display.type);
  url.searchParams.set("sub_issue", String(effectiveDisplay(display).sub_issue));
  return url.toString();
}

export function applyPreset(
  preset: FilterPreset | undefined,
  filters: IIssueFilterOptions,
  display: IIssueDisplayFilterOptions,
  staticView = false
) {
  // Legacy dashboard links add conditions to Assigned / Created / Subscribed.
  // A copied link replaces any local settings, including an explicitly cleared field.
  if (!preset) return { filters, display };
  const selectedDisplay = { ...display, ...preset.display };
  // Spreadsheet excludes sub-issues. Use the list if a shared link includes them.
  if (preset.display.sub_issue && display.layout === "spreadsheet") selectedDisplay.layout = "list";
  return {
    filters: staticView && !preset.exact ? { ...filters, ...preset.filters } : preset.filters,
    display: selectedDisplay,
  };
}
