import React, { useState } from "react";

export const FEATURE_ID = "R40-F12";
export const CANONICAL_ROUTE = "/api/v2/open_source_jira_plane/typed-mcp-server-tool-schema-contract";
export const ALIAS_ROUTE = "/api/v2/r40/mcp-gateway";

export function R40F12Panel({ workspaceSlug }: { workspaceSlug: string }) {
  const [status, setStatus] = useState<string>("idle");
  async function refresh() {
    setStatus("loading");
    const resp = await fetch(CANONICAL_ROUTE, { method: "GET", credentials: "include" });
    setStatus(resp.ok ? "ready" : `error:${resp.status}`);
  }
  return (
    <section data-testid="r40-f12-panel">
      <h2>R40-F12 (typed-mcp-server-tool-schema-contract) — {workspaceSlug}</h2>
      <button type="button" onClick={refresh}>Load Records</button>
      <p>Status: {status}</p>
    </section>
  );
}
