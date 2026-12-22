const assert = require("node:assert/strict");
const test = require("node:test");
require("./register-typescript.cjs");
const { discoverPanels, readCatalog } = require("components/r40-features/catalog");

const first = { id: "R40-F01", slug: "first" };
const last = { id: "R40-F80", slug: "last" };
const catalog = { workspace: "scope", role: "member", features: [first, last] };
const available = new Map([[first.id, true]]);

test("only built panels with a server grant appear in the current workspace", () => {
  assert.deepEqual(readCatalog(catalog, "scope", available), { role: "member", features: [first] });
  assert.deepEqual(readCatalog({ ...catalog, features: [] }, "scope", available).features, []);
  for (const response of [null, {}, { ...catalog, role: "viewer" }, { ...catalog, workspace: "other" }]) {
    assert.throws(() => readCatalog(response, "scope", available), /scope/);
  }
});

test("malformed or duplicated feature declarations are rejected", () => {
  for (const features of [[null], [first, first], [{ ...first, slug: "../other" }], [{ ...first, id: "R40-F81" }]]) {
    assert.throws(() => readCatalog({ ...catalog, features }, "scope", available), /declaration/);
  }
});

test("panel discovery validates filenames and exports before rendering", async () => {
  const React = require("react");
  const { renderToStaticMarkup } = require("react-dom/server");
  function R40F01Panel({ workspaceSlug }) {
    return React.createElement("h1", null, workspaceSlug);
  }
  const load = async () => ({ FEATURE_ID: first.id, R40F01Panel });
  assert.throws(() => discoverPanels({ "./f81_late.tsx": load }), /filename/);
  assert.throws(() => discoverPanels({ "./f01_one.tsx": load, "./f01_two.tsx": load }), /Duplicate/);
  const loaders = discoverPanels({ "./f01_one.tsx": load, "./f80_last.tsx": load });
  const panel = await loaders.get(first.id)();
  assert.equal(renderToStaticMarkup(React.createElement(panel.default, { workspaceSlug: "scope" })), "<h1>scope</h1>");
  await assert.rejects(loaders.get(last.id)(), /contract/);
});
