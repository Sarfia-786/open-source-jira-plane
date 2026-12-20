import React, { useState } from "react";

export const FEATURE_ID = "R40-F52";
export const CANONICAL_ROUTE = "/api/v2/open_source_jira_plane/holiday-ooo-aware-capacity-burnout-guardrail";
export const ALIAS_ROUTE = "/api/v2/r40/capacity-guardrail";

export function R40F52Panel({ workspaceSlug }: { workspaceSlug: string }) {
  const [status, setStatus] = useState<string>("idle");
  async function refresh() {
    setStatus("loading");
    const resp = await fetch(CANONICAL_ROUTE, { method: "GET", credentials: "include" });
    setStatus(resp.ok ? "ready" : `error:${resp.status}`);
  }
  return (
    <section data-testid="r40-f52-panel">
      <h2>R40-F52 (holiday-ooo-aware-capacity-burnout-guardrail) — {workspaceSlug}</h2>
      <button type="button" onClick={refresh}>Load Records</button>
      <p>Status: {status}</p>
    </section>
  );
}
