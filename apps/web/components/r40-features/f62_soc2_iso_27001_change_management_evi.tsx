import React, { useState } from "react";

export const FEATURE_ID = "R40-F62";
export const CANONICAL_ROUTE = "/api/v2/open_source_jira_plane/soc2-iso-27001-change-management-evidence-exporter";
export const ALIAS_ROUTE = "/api/v2/r40/change-evidence";

export function R40F62Panel({ workspaceSlug }: { workspaceSlug: string }) {
  const [status, setStatus] = useState<string>("idle");
  async function refresh() {
    setStatus("loading");
    const resp = await fetch(CANONICAL_ROUTE, { method: "GET", credentials: "include" });
    setStatus(resp.ok ? "ready" : `error:${resp.status}`);
  }
  return (
    <section data-testid="r40-f62-panel">
      <h2>R40-F62 (soc2-iso-27001-change-management-evidence-exporter) — {workspaceSlug}</h2>
      <button type="button" onClick={refresh}>Load Records</button>
      <p>Status: {status}</p>
    </section>
  );
}
