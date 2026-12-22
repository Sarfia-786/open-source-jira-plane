import React, { useState } from "react";

export const FEATURE_ID = "R40-F76";
export const CANONICAL_ROUTE = "/api/v2/open_source_jira_plane/event-driven-r03-automation-webhook-dlq-bus";
export const ALIAS_ROUTE = "/api/v2/r40/automation-dlq-bus";

export function R40F76Panel({ workspaceSlug }: { workspaceSlug: string }) {
  const [status, setStatus] = useState<string>("idle");
  async function refresh() {
    setStatus("loading");
    const resp = await fetch(CANONICAL_ROUTE, { method: "GET", credentials: "include" });
    setStatus(resp.ok ? "ready" : `error:${resp.status}`);
  }
  return (
    <section data-testid="r40-f76-panel">
      <h2>R40-F76 (event-driven-r03-automation-webhook-dlq-bus) — {workspaceSlug}</h2>
      <button type="button" onClick={refresh}>Load Records</button>
      <p>Status: {status}</p>
    </section>
  );
}
