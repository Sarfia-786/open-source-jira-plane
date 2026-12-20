import React, { useState } from "react";

export const FEATURE_ID = "R40-F08";
export const CANONICAL_ROUTE = "/api/v2/open_source_jira_plane/mcp-project-cycle-control-server";
export const ALIAS_ROUTE = "/api/v2/r40/mcp-control";

export function R40F08Panel({ workspaceSlug }: { workspaceSlug: string }) {
  const [status, setStatus] = useState<string>("idle");
  async function refresh() {
    setStatus("loading");
    const resp = await fetch(CANONICAL_ROUTE, { method: "GET", credentials: "include" });
    setStatus(resp.ok ? "ready" : `error:${resp.status}`);
  }
  return (
    <section data-testid="r40-f08-panel">
      <h2>R40-F08 (mcp-project-cycle-control-server) — {workspaceSlug}</h2>
      <button type="button" onClick={refresh}>Load Records</button>
      <p>Status: {status}</p>
    </section>
  );
}
