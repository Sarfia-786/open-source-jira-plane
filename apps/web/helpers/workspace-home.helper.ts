import type { RecentVisit, VisitTarget } from "services/workspace-home.service";

const routes = {
  project: "issues",
  issue: "issues",
  page: "pages",
  cycle: "cycles",
  module: "modules",
  view: "views",
};
const uuid = /^[a-f\d]{8}-(?:[a-f\d]{4}-){3}[a-f\d]{12}$/i;

// Only record recognized workspace entities. Never keep query strings, URLs
// with tokens, user-entered titles, or unrelated settings routes.
export function visitTarget(
  pathname: string,
  query: Record<string, string | string[] | undefined>,
  peek?: { workspaceSlug: string; issueId: string }
): VisitTarget | undefined {
  if (peek && peek.workspaceSlug === query.workspaceSlug && uuid.test(peek.issueId))
    return { kind: "issue", entity_id: peek.issueId };
  const project = query.projectId;
  if (typeof project !== "string" || !uuid.test(project)) return;
  const base = "/[workspaceSlug]/projects/[projectId]/";
  for (const kind of Object.keys(routes) as VisitTarget["kind"][]) {
    const path = base + routes[kind];
    if (pathname === path) return { kind: "project", entity_id: project };
    const key = kind + "Id";
    const id = query[key];
    if (kind !== "project" && pathname === `${path}/[${key}]` && typeof id === "string" && uuid.test(id))
      return { kind, entity_id: id };
  }
}

export function visitHref(slug: string, visit: RecentVisit) {
  const base = `/${encodeURIComponent(slug)}/projects/${visit.project_id}/${routes[visit.kind]}`;
  return visit.kind === "project" ? base : `${base}/${visit.entity_id}`;
}
