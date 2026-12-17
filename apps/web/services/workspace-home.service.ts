import { APIService } from "services/api.service";
import { API_BASE_URL } from "helpers/common.helper";

export type HomeWidget = "quick-links" | "recent-visits" | "stickies" | "drafts" | "overview";
export type HomeSettings = {
  widgets: HomeWidget[];
  projects: { id: string; name: string; identifier: string }[];
  project_drafts: { id: string; name: string; project_id: string; project__identifier: string }[];
};

type Item = { id: string; updated_at: string };
export type QuickLink = Item & { title: string; url: string; pinned: boolean };
export type Sticky = Item & { body: string; color: "amber" | "green" | "blue" | "rose" };
export type Draft = Item & { name: string; description: string; project_id: string | null };
export type VisitTarget = {
  kind: "project" | "issue" | "module" | "cycle" | "page" | "view";
  entity_id: string;
};
export type RecentVisit = Item &
  VisitTarget & {
    name: string;
    project_id: string;
    identifier?: string;
    sequence_id?: number;
  };

type Collections = { "quick-links": QuickLink; stickies: Sticky; drafts: Draft; "recent-visits": RecentVisit };
export type Collection = keyof Collections;
export type EditableCollection = Exclude<Collection, "recent-visits">;
export type HomeScope = { slug: string; userId: string };
export const homeKey = ({ slug, userId }: HomeScope, key: Collection | "home") =>
  ["workspace-home", slug, userId, key] as const;

const root = (slug: string) => `/api/workspaces/${encodeURIComponent(slug)}/home/`;

export class WorkspaceHomeService extends APIService {
  constructor() {
    super(API_BASE_URL);
  }

  async settings(slug: string): Promise<HomeSettings> {
    return (await this.get(root(slug))).data;
  }

  async setWidgets(slug: string, widgets: HomeWidget[]) {
    await this.patch(root(slug), { widgets });
  }

  async list<K extends Collection>(slug: string, key: K): Promise<Collections[K][]> {
    return (await this.get(`${root(slug)}${key}/`)).data;
  }

  async save<K extends EditableCollection>(
    slug: string,
    key: K,
    id: string | undefined,
    data: Partial<Omit<Collections[K], keyof Item>>
  ) {
    const url = `${root(slug)}${key}/`;
    if (id) await this.patch(`${url}${id}/`, data);
    else await this.post(url, data);
  }

  async remove(slug: string, key: Collection, id: string) {
    await this.delete(`${root(slug)}${key}/${id}/`);
  }

  async visit(slug: string, target: VisitTarget) {
    await this.post(`${root(slug)}recent-visits/`, target);
  }

  async clearVisits(slug: string) {
    await this.delete(`${root(slug)}recent-visits/clear/`);
  }

  async publish(slug: string, id: string): Promise<{ id: string; project_id: string }> {
    return (await this.post(`${root(slug)}drafts/${id}/publish/`, {})).data;
  }
}

export const homeService = new WorkspaceHomeService();
