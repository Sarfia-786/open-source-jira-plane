import assert from "node:assert/strict";
import { globSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { matchRoutes } from "react-router";
import { destination, pagePath, routeQuery, setQueryParam } from "./routes.ts";

for (const [app, count, base] of [
  ["web", 67, "/"],
  ["space", 7, "/spaces/"],
]) {
  test(
    app +
      " pages round-trip through React Router, including nested index routes",
    () => {
      const files = globSync("pages/**/*.tsx", { cwd: "apps/" + app }).map(
        (path) => path.replaceAll("\\", "/"),
      );
      assert.equal(files.length, count);
      if (app === "web") {
        assert.ok(files.includes("pages/god-mode/workspaces.tsx"));
        assert.ok(files.includes("pages/god-mode/environment.tsx"));
        assert.ok(files.includes("pages/[workspaceSlug]/r40-hub/index.tsx"));
      }
      const routes = files.map((file) => ({
        ...pagePath("./" + file),
        id: file,
      }));
      for (const route of routes) {
        const sample = route.pattern.replace(/\[(\w+)\]/g, "test-$1");
        const [match] = matchRoutes(routes, base + sample.slice(1), base);
        assert.equal(match.route.id, route.id, sample);
        assert.equal(
          destination({ pathname: route.pattern, query: match.params }),
          sample,
        );
      }
      assert.equal(matchRoutes(routes, base + "no/such/route", base), null);
      assert.equal(
        matchRoutes(routes, base + "404", base)[0].route.id,
        "pages/404.tsx",
      );
    },
  );
}

test("slugs override search keys, repeats survive and removing peek leaves filters intact", () => {
  const query = routeQuery(
    "?projectId=wrong&labels=a%2Bb&labels=red&peekId=9",
    {
      workspaceSlug: "ACME Co",
      projectId: "p-1",
    },
  );
  const pathname = "/[workspaceSlug]/projects/[projectId]/issues";
  assert.equal(
    destination({ pathname, query }),
    "/ACME%20Co/projects/p-1/issues?labels=a%2Bb&labels=red&peekId=9",
  );
  assert.equal(
    destination({ pathname, query: { ...query, peekId: undefined } }),
    "/ACME%20Co/projects/p-1/issues?labels=a%2Bb&labels=red",
  );
  assert.equal(query.peekId, "9");
  assert.throws(() => destination({ pathname }), /Missing path parameter/);
});

test("Space board selection preserves repeated filters, the open issue and the login return fragment", () => {
  const path =
    "/acme/my%20project?labels=a%2Bb&labels=red&peekId=9&ref=invite#notes";
  const list = setQueryParam(path, "board", "list");
  assert.equal(list, path.replace("#notes", "&board=list#notes"));
  const kanban = setQueryParam(list, "board", "kanban");
  assert.equal(kanban, list.replace("board=list", "board=kanban"));
  assert.equal(
    destination(
      routeQuery("?next_path=" + encodeURIComponent(kanban), {}).next_path,
    ),
    kanban,
  );
});

test("login returns retain query and hash and reject external destinations", () => {
  const path = "/acme/p-1?board=list&labels=1%2C2#notes";
  assert.equal(
    destination(
      routeQuery("?next_path=" + encodeURIComponent(path), {}).next_path,
    ),
    path,
  );
  for (const url of [
    "https://example.org",
    "//example.org",
    "/\\example.org",
    "javascript:alert(1)",
    "/\n/example.org",
  ]) {
    assert.equal(destination(url), "/");
  }
});

test("the workspace dependency graph has no Next.js runtime", () => {
  const lock = readFileSync("pnpm-lock.yaml", "utf8");
  assert.doesNotMatch(
    lock,
    /^\s*["']?\/?(?:next|@next\/[^@]+|@sentry\/nextjs|next-pwa)@/m,
  );
  for (const app of ["web", "space"]) {
    const { dependencies } = JSON.parse(
      readFileSync("apps/" + app + "/package.json", "utf8"),
    );
    assert.match(dependencies.react, /^19\./);
    assert.match(dependencies["react-router"], /^8\./);
  }
});

test("Space return destination survives fallback, a view switch, and a second sign-in", () => {
  const path = "/team/alpha?ref=a%2Bb&priorities=high&priorities=urgent#notes";
  const list = setQueryParam(path, "board", "list");
  const kanban = setQueryParam(list, "board", "kanban");
  assert.equal(
    kanban,
    "/team/alpha?ref=a%2Bb&priorities=high&priorities=urgent&board=kanban#notes",
  );
  const params = new URLSearchParams({ next_path: kanban });
  assert.equal(
    destination(routeQuery(params.toString(), {}).next_path),
    kanban,
  );
  assert.equal(setQueryParam(kanban, "board", "list"), list);
  assert.equal(setQueryParam(list, "board", "list"), list);
});
