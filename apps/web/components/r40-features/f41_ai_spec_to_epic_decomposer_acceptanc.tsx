import React, { useState } from "react";

export const FEATURE_ID = "R40-F41";
export const CANONICAL_ROUTE = "/api/v2/open_source_jira_plane/ai-spec-to-epic-decomposer-acceptance-criteria";
export const ALIAS_ROUTE = "/api/v2/r40/spec-decomposer";

export function R40F41Panel({ workspaceSlug }: { workspaceSlug: string }) {
  const [status, setStatus] = useState<string>("idle");
  async function refresh() {
    setStatus("loading");
    const resp = await fetch(CANONICAL_ROUTE, { method: "GET", credentials: "include" });
    setStatus(resp.ok ? "ready" : `error:${resp.status}`);
  }
  return (
    <section data-testid="r40-f41-panel">
      <h2>R40-F41 (ai-spec-to-epic-decomposer-acceptance-criteria) — {workspaceSlug}</h2>
      <button type="button" onClick={refresh}>Load Records</button>
      <p>Status: {status}</p>
    </section>
  );
}
