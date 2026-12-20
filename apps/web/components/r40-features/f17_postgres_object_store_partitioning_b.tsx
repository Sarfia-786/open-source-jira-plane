import React, { useState } from "react";

export const FEATURE_ID = "R40-F17";
export const CANONICAL_ROUTE = "/api/v2/open_source_jira_plane/postgres-object-store-partitioning-backup";
export const ALIAS_ROUTE = "/api/v2/r40/storage-partitioning";

export function R40F17Panel({ workspaceSlug }: { workspaceSlug: string }) {
  const [status, setStatus] = useState<string>("idle");
  async function refresh() {
    setStatus("loading");
    const resp = await fetch(CANONICAL_ROUTE, { method: "GET", credentials: "include" });
    setStatus(resp.ok ? "ready" : `error:${resp.status}`);
  }
  return (
    <section data-testid="r40-f17-panel">
      <h2>R40-F17 (postgres-object-store-partitioning-backup) — {workspaceSlug}</h2>
      <button type="button" onClick={refresh}>Load Records</button>
      <p>Status: {status}</p>
    </section>
  );
}
