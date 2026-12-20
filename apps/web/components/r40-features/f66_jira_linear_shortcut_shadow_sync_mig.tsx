import React, { useState } from "react";

export const FEATURE_ID = "R40-F66";
export const CANONICAL_ROUTE = "/api/v2/open_source_jira_plane/jira-linear-shortcut-shadow-sync-migrator";
export const ALIAS_ROUTE = "/api/v2/r40/shadow-migrator";

export function R40F66Panel({ workspaceSlug }: { workspaceSlug: string }) {
  const [status, setStatus] = useState<string>("idle");
  async function refresh() {
    setStatus("loading");
    const resp = await fetch(CANONICAL_ROUTE, { method: "GET", credentials: "include" });
    setStatus(resp.ok ? "ready" : `error:${resp.status}`);
  }
  return (
    <section data-testid="r40-f66-panel">
      <h2>R40-F66 (jira-linear-shortcut-shadow-sync-migrator) — {workspaceSlug}</h2>
      <button type="button" onClick={refresh}>Load Records</button>
      <p>Status: {status}</p>
    </section>
  );
}
