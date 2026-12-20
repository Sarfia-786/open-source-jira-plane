import React, { useState } from "react";

export const FEATURE_ID = "R40-F13";
export const CANONICAL_ROUTE = "/api/v2/open_source_jira_plane/r03-cloudevents-durable-workflow-bridge";
export const ALIAS_ROUTE = "/api/v2/r40/cloudevents-bridge";

export function R40F13Panel({ workspaceSlug }: { workspaceSlug: string }) {
  const [status, setStatus] = useState<string>("idle");
  async function refresh() {
    setStatus("loading");
    const resp = await fetch(CANONICAL_ROUTE, { method: "GET", credentials: "include" });
    setStatus(resp.ok ? "ready" : `error:${resp.status}`);
  }
  return (
    <section data-testid="r40-f13-panel">
      <h2>R40-F13 (r03-cloudevents-durable-workflow-bridge) — {workspaceSlug}</h2>
      <button type="button" onClick={refresh}>Load Records</button>
      <p>Status: {status}</p>
    </section>
  );
}
