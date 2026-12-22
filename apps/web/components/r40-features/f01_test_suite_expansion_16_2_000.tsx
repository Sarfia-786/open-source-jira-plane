import React, { useState } from "react";

export const FEATURE_ID = "R40-F01";
export const CANONICAL_ROUTE = "/open_source_jira_plane/test-suite-expansion-16-2-000";
export const ALIAS_ROUTE = "";

export function R40F01Panel({ workspaceSlug }: { workspaceSlug: string }) {
  const [status, setStatus] = useState<string>("idle");
  async function refresh() {
    setStatus("loading");
    const resp = await fetch(CANONICAL_ROUTE, { method: "GET", credentials: "include" });
    setStatus(resp.ok ? "ready" : `error:${resp.status}`);
  }
  return (
    <section data-testid="r40-f01-panel">
      <h2>R40-F01 (test-suite-expansion-16-2-000) — {workspaceSlug}</h2>
      <button type="button" onClick={refresh}>Load Records</button>
      <p>Status: {status}</p>
    </section>
  );
}
