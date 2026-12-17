// Deliberate negative control for the draft CI rollout. Must be rejected.
const test = require("node:test");
const assert = require("node:assert/strict");
test.skip("a stale session must not receive a private asset", () => assert.fail("this disabled case must block CI"));
