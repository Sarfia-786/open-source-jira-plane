// From the repo root: NODE_PATH=web node --test web/tests/analytics.test.cjs
const assert = require("node:assert/strict");
const fs = require("node:fs");
const test = require("node:test");
const ts = require("typescript");

// Use the workspace TypeScript compiler without requiring a second test runner.
require.extensions[".ts"] = (module, filename) => {
  const { outputText } = ts.transpileModule(fs.readFileSync(filename, "utf8"), {
    fileName: filename,
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, esModuleInterop: true },
  });
  module._compile(outputText, filename);
};

const { prepareAnalyticsData, barData, lineData, pieData } = require("../helpers/analytics.helper");
const { ANALYTICS } = require("../constants/fetch-keys");
const { AnalyticsService } = require("../services/analytics.service");

const params = {
  x_axis: "priority",
  y_axis: "estimate",
  segment: "project_id",
  chart_type: "area",
  project: ["alpha", "beta"],
};
const response = {
  chart_type: "area",
  dimensions: [
    { key: "high", label: "High" },
    { key: "medium", label: "Medium" },
    { key: "low", label: "Low" },
  ],
  groups: [
    { key: "alpha", label: "ALP · Alpha" },
    { key: "beta", label: "BET · Beta" },
  ],
  totals: { high: 6, medium: 0, low: 2 },
  distribution: {
    low: [{ segment: "beta", estimate: 2 }],
    medium: [{ segment: "beta", estimate: 0 }],
    high: [{ segment: "alpha", estimate: 6 }],
  },
};

test("bars, lines and areas preserve category and project order and fill absent cells", () => {
  const chart = prepareAnalyticsData(response, params);
  assert.equal(chart.type, "area");
  assert.equal(chart.groupLabel, "Project");
  assert.deepEqual(barData(chart), [
    { dimension: "high", alpha: 6, beta: 0 },
    { dimension: "medium", alpha: 0, beta: 0 },
    { dimension: "low", alpha: 0, beta: 2 },
  ]);
  assert.deepEqual(lineData(chart)[1], {
    id: "beta",
    data: [
      { x: "high", y: 0 },
      { x: "medium", y: 0 },
      { x: "low", y: 2 },
    ],
  });
});

test("pie and donut slice each project independently and skip zeroes", () => {
  const chart = prepareAnalyticsData(response, params);
  assert.deepEqual(
    pieData(chart, "alpha").map(({ label, value }) => [label, value]),
    [["High", 6]]
  );
  assert.deepEqual(
    pieData(chart, "beta").map(({ label, value }) => [label, value]),
    [["Low", 2]]
  );
});

test("row totals are independent of overlapping categories with identical labels", () => {
  const chart = prepareAnalyticsData(
    {
      ...response,
      dimensions: [response.dimensions[0]],
      groups: [
        { key: "id-1", label: "QA" },
        { key: "id-2", label: "QA" },
      ],
      totals: { high: 1 },
      distribution: {
        high: [
          { segment: "id-1", count: 1 },
          { segment: "id-2", count: 1 },
        ],
      },
    },
    { ...params, y_axis: "issue_count", segment: "labels__id" }
  );
  assert.equal(chart.overlapping, true);
  assert.equal(chart.rows[0].total, 1);
  assert.deepEqual(chart.rows[0].values, { "id-1": 1, "id-2": 1 });
});

test("ungrouped measures use a single series and retain zero totals and unset values", () => {
  const chart = prepareAnalyticsData(
    {
      ...response,
      groups: [],
      dimensions: [{ key: "None", label: "Unassigned" }],
      totals: { None: 0 },
      distribution: { None: [{ estimate: 0 }] },
    },
    { ...params, x_axis: "assignees__id", segment: null }
  );
  assert.equal(chart.groupLabel, undefined);
  assert.deepEqual(barData(chart), [{ dimension: "None", estimate: 0 }]);
  assert.deepEqual(pieData(chart, "estimate"), []);
  assert.equal(chart.rows[0].label, "Unassigned");
});

test("cache entries are scoped to all chart options, project filters, cycle and module", () => {
  const options = [
    params,
    ...Object.entries({
      chart_type: "pie",
      project: ["beta"],
      cycle: "one",
      module: "one",
      segment: null,
      x_axis: "start_date",
      y_axis: "issue_count",
    }).map(([key, value]) => ({ ...params, [key]: value })),
  ];
  assert.equal(new Set(options.map((option) => ANALYTICS("metrics", option))).size, options.length);
});

test("chart preview and export send the same query including nested scopes", async () => {
  const service = new AnalyticsService();
  const query = { ...params, cycle: "one", module: "two" };
  service.get = async (url, options) => {
    assert.equal(url, "/api/workspaces/metrics/analytics/");
    assert.deepEqual(options.params, { ...query, project: "alpha,beta" });
    return { data: response };
  };
  service.post = async (url, data) => {
    assert.equal(url, "/api/workspaces/metrics/export-analytics/");
    assert.deepEqual(data, query);
    return { data: { task_id: "job" } };
  };
  assert.equal(await service.getAnalytics("metrics", query), response);
  assert.equal((await service.exportAnalytics("metrics", query)).task_id, "job");
});
