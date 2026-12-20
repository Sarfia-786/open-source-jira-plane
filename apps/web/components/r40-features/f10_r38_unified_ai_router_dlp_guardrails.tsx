import React, { useState } from "react";

export const FEATURE_ID = "R40-F10";
export const CANONICAL_ROUTE = "/api/v2/open_source_jira_plane/r38-unified-ai-router-dlp-guardrails";
export const ALIAS_ROUTE = "/api/v2/r40/ai-router-dlp";

export function R40F10Panel({ workspaceSlug }: { workspaceSlug: string }) {
  const [status, setStatus] = useState<string>("idle");
  async function refresh() {
    setStatus("loading");
    const resp = await fetch(CANONICAL_ROUTE, { method: "GET", credentials: "include" });
    setStatus(resp.ok ? "ready" : `error:${resp.status}`);
  }
  return (
    <section data-testid="r40-f10-panel">
      <h2>R40-F10 (r38-unified-ai-router-dlp-guardrails) — {workspaceSlug}</h2>
      <button type="button" onClick={refresh}>Load Records</button>
      <p>Status: {status}</p>
    </section>
  );
}
