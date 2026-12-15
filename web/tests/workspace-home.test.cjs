// Run from the repository root with NODE_PATH=web node --test web/tests/workspace-home.test.cjs
const assert = require("node:assert/strict");
const fs = require("node:fs");
const test = require("node:test");
const ts = require("typescript");

require.extensions[".ts"] = (module, filename) => {
  const { outputText } = ts.transpileModule(fs.readFileSync(filename, "utf8"), {
    fileName: filename,
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, esModuleInterop: true },
  });
  module._compile(outputText, filename);
};

const { homeKey, WorkspaceHomeService } = require("../services/workspace-home.service");
const { visitTarget, visitHref } = require("../helpers/workspace-home.helper");

const projectId = "31afccc0-a7b4-4dfa-bae2-4c1f482dc425";
const id = "e79866c1-6218-420c-a875-135c209d8f8d";
const prefix = "/[workspaceSlug]/projects/[projectId]/";
const query = { workspaceSlug: "studio", projectId };

test("project and detail visits round-trip through the workspace routes", () => {
  for (const kind of ["issue", "page", "module", "cycle", "view"]) {
    const key = kind + "Id";
    const route = prefix + kind + "s";
    const project = visitTarget(route, query);
    assert.deepEqual(project, { kind: "project", entity_id: projectId });
    assert.equal(visitHref("studio", { ...project, project_id: projectId }), `/studio/projects/${projectId}/issues`);
    const target = visitTarget(route + "/[" + key + "]", { ...query, [key]: id, token: "private" });
    assert.deepEqual(target, { kind, entity_id: id });
    assert.equal(
      visitHref("studio", { ...target, project_id: projectId }),
      `/studio/projects/${projectId}/${kind}s/${id}`
    );
  }
});

test("unrelated pages and invalid targets are not written to history", () => {
  assert.equal(visitTarget(prefix + "settings", { ...query, issueId: id }), undefined);
  assert.equal(visitTarget(prefix + "issues/[issueId]", { ...query, issueId: "invalid" }), undefined);
  assert.equal(visitTarget(prefix + "modules/[moduleId]", { ...query, moduleId: [id] }), undefined);
  assert.equal(visitTarget("/[workspaceSlug]", query), undefined);
});

test("peek visits take precedence only within the active workspace", () => {
  const peek = { workspaceSlug: "studio", issueId: id };
  assert.deepEqual(visitTarget(prefix + "issues", query, peek), { kind: "issue", entity_id: id });
  assert.equal(visitTarget("/[workspaceSlug]", { workspaceSlug: "other" }, peek), undefined);
});

test("private SWR data stays separate across accounts, workspaces and widgets", () => {
  const scope = { slug: "studio", userId: "alice" };
  const key = homeKey(scope, "stickies");
  assert.notDeepEqual(key, homeKey({ ...scope, userId: "bob" }, "stickies"));
  assert.notDeepEqual(key, homeKey({ ...scope, slug: "other" }, "stickies"));
  assert.notDeepEqual(key, homeKey(scope, "drafts"));
});

test("Home uses scoped endpoints and publishes the saved draft by ID", async () => {
  const service = new WorkspaceHomeService();
  const requests = [];
  const root = "/api/workspaces/studio/home/";
  for (const method of ["get", "post", "patch", "delete"]) {
    service[method] = async (url, data) => {
      requests.push([method, url.slice(root.length), data]);
      assert.ok(url.startsWith(root));
      return { data: { id } };
    };
  }
  await service.settings("studio");
  await service.setWidgets("studio", ["drafts"]);
  await service.save("studio", "quick-links", id, { pinned: false });
  await service.save("studio", "stickies", undefined, { body: "Review" });
  await service.visit("studio", { kind: "project", entity_id: projectId });
  await service.clearVisits("studio");
  await service.list("studio", "drafts");
  assert.deepEqual(await service.publish("studio", id), { id });
  assert.deepEqual(requests, [
    ["get", "", undefined],
    ["patch", "", { widgets: ["drafts"] }],
    ["patch", `quick-links/${id}/`, { pinned: false }],
    ["post", "stickies/", { body: "Review" }],
    ["post", "recent-visits/", { kind: "project", entity_id: projectId }],
    ["delete", "recent-visits/clear/", undefined],
    ["get", "drafts/", undefined],
    ["post", `drafts/${id}/publish/`, {}],
  ]);
});
