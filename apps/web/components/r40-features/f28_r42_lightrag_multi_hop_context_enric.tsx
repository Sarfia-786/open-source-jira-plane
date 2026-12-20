import React, { useState } from "react";

export const FEATURE_ID = "R40-F28";
export const CANONICAL_ROUTE = "/api/v2/open_source_jira_plane/r42-lightrag-multi-hop-context-enrichment";
export const ALIAS_ROUTE = "/api/v2/r40/graph-rag";

export function R40F28Panel({ workspaceSlug }: { workspaceSlug: string }) {
  const [status, setStatus] = useState<string>("idle");
  async function refresh() {
    setStatus("loading");
    const resp = await fetch(CANONICAL_ROUTE, { method: "GET", credentials: "include" });
    setStatus(resp.ok ? "ready" : `error:${resp.status}`);
  }
  return (
    <section data-testid="r40-f28-panel">
      <h2>R40-F28 (r42-lightrag-multi-hop-context-enrichment) — {workspaceSlug}</h2>
      <button type="button" onClick={refresh}>Load Records</button>
      <p>Status: {status}</p>
    </section>
  );
}
