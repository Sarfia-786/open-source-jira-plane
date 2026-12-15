// Run from the repository root with NODE_PATH=web node --test web/tests/issue-filters.test.cjs
const assert = require("node:assert/strict");
const test = require("node:test");
const fs = require("node:fs");
const ts = require("typescript");

// Exercise the actual stores without a browser or an additional test runner.
require.extensions[".ts"] = (module, filename) => {
  const { outputText } = ts.transpileModule(fs.readFileSync(filename, "utf8"), {
    fileName: filename,
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, esModuleInterop: true },
  });
  module._compile(outputText, filename);
};

const {
  applyPreset,
  filterParams,
  normalizeFilters,
  presetLink,
  readPreset,
  toggleFilter,
} = require("components/filters/presets");
const { ProjectIssuesFilter } = require("store/issue/project/filter.store");
const { CycleIssuesFilter } = require("store/issue/cycle/filter.store");
const { ModuleIssuesFilter } = require("store/issue/module/filter.store");
const { ProjectViewIssuesFilter } = require("store/issue/project-views/filter.store");
const { WorkspaceIssuesFilter } = require("store/issue/workspace/filter.store");

const filters = {
  priority: ["urgent", "high"],
  state: ["s"],
  state_group: ["started"],
  labels: ["red", "blue"],
  assignees: ["a", "b"],
  cycle: ["c"],
  module: ["m", "n"],
  start_date: ["2026-01-01;after", "2026-01-31;before"],
  target_date: ["1_weeks;after;fromnow"],
};
const display = { layout: "list", type: "active", sub_issue: false };
const href = "https://plane.example/work/projects/p/issues?peekIssue=i&module=old&subscriber=old#details";
const link = new URL(presetLink(href, filters, display));
const preset = readPreset(Object.fromEntries(link.searchParams));

test("a copied link restores all fields and removes stale values while retaining navigation", () => {
  assert.equal(link.searchParams.get("peekIssue"), "i");
  assert.equal(link.hash, "#details");
  assert.equal(link.searchParams.has("subscriber"), false);
  assert.equal(link.searchParams.get("module"), "m,n");
  assert.deepEqual(preset.filters, filters);
  assert.deepEqual(preset.display, { type: "active", sub_issue: false });
  assert.equal(presetLink(link.href, preset.filters, preset.display), link.href);
});

test("repeated and CSV values match saved arrays and omit absent and unrelated params", () => {
  assert.deepEqual(
    normalizeFilters({
      state: ["s,null", "", "s"],
      labels: ["red,blue", "red"],
      assignees: null,
      projectId: "p",
      order_by: "priority",
    }),
    { state: ["s"], labels: ["red", "blue"] }
  );
  assert.equal(readPreset({ workspaceSlug: "work", peekIssue: "i" }), undefined);
  assert.deepEqual(filterParams({ cycle: [], module: null, target_date: ["2026-01-31;before"] }), {
    target_date: "2026-01-31;before",
  });
});

test("toggling and date ranges do not mutate existing saved selections", () => {
  const original = Object.freeze(["a", "b"]);
  assert.deepEqual(toggleFilter(original, "b"), ["a"]);
  assert.deepEqual(toggleFilter(original, ["a", "c"]), ["a", "b", "c"]);
  assert.deepEqual(toggleFilter(null, filters.start_date), filters.start_date);
});

test("a shared link that includes sub-issues survives spreadsheet preferences", () => {
  const selected = applyPreset(
    readPreset({ priority: "high", sub_issue: "true", filters: "1" }),
    {},
    { layout: "spreadsheet", sub_issue: false }
  );
  assert.equal(selected.display.layout, "list");
  assert.equal(selected.display.sub_issue, true);
});

test("dashboard links preserve assignment while exact links can clear it", () => {
  const base = { assignees: ["me"] };
  assert.deepEqual(applyPreset(readPreset({ priority: "low" }), base, display, true).filters, {
    ...base,
    priority: ["low"],
  });
  const clear = new URL(presetLink(href, {}, { layout: "spreadsheet", sub_issue: true }));
  const restored = applyPreset(readPreset(Object.fromEntries(clear.searchParams)), base, display, true);
  assert.deepEqual(restored.filters, {});
  assert.equal(restored.display.type, null);
  assert.equal(restored.display.sub_issue, false);
});

const root = { projectId: "p", cycleId: "c", moduleId: "m", viewId: "v", globalViewId: "v" };
for (const [Store, method, args] of [
  [ProjectIssuesFilter, "fetchProjectIssueFilters", ["work", "p"]],
  [CycleIssuesFilter, "fetchCycleIssueFilters", ["work", "p", "c"]],
  [ModuleIssuesFilter, "fetchModuleIssueFilters", ["work", "p", "m"]],
  [ProjectViewIssuesFilter, "getViewDetails", ["work", "p", "v"]],
  [WorkspaceIssuesFilter, "getViewDetails", ["work", "v"]],
]) {
  test(`${Store.name} sends the same API parameters after URL and saved-view hydration`, async () => {
    const store = new Store(root);
    const layouts =
      Store === WorkspaceIssuesFilter
        ? ["spreadsheet", "list"]
        : ["list", "kanban", "spreadsheet", "calendar", "gantt_chart"];
    for (const layout of layouts) {
      const saved = { filters, display_filters: { ...display, layout } };
      store.issueFilterService[method] = async () => saved;
      await store.fetchFilters(...args);
      const savedParams = store.appliedFilters;
      assert.deepEqual(savedParams, { ...filterParams(filters), type: "active", sub_issue: false }, layout);
      store.issueFilterService[method] = async () => ({
        filters: { labels: ["stale"] },
        display_filters: { layout, type: "backlog" },
      });
      await store.fetchFilters(...args, preset);
      assert.deepEqual(store.appliedFilters, savedParams, layout);
      assert.deepEqual(saved.filters, filters);
    }
  });
}
