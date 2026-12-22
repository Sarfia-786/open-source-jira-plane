import React, { useState } from "react";

export const FEATURE_ID = "R40-F09";
export const CANONICAL_ROUTE = "/api/v2/open_source_jira_plane/r22-authzed-rebac-tenant-isolation";
export const ALIAS_ROUTE = "/api/v2/r40/rebac-isolation";

export function R40F09Panel({ workspaceSlug }: { workspaceSlug: string }) {
  const [status, setStatus] = useState<string>("idle");
  async function refresh() {
    setStatus("loading");
    const resp = await fetch(CANONICAL_ROUTE, { method: "GET", credentials: "include" });
    setStatus(resp.ok ? "ready" : `error:${resp.status}`);
  }
  return (
    <section data-testid="r40-f09-panel">
      <h2>R40-F09 (r22-authzed-rebac-tenant-isolation) — {workspaceSlug}</h2>
      <button type="button" onClick={refresh}>Load Records</button>
      <p>Status: {status}</p>
    </section>
  );
}
