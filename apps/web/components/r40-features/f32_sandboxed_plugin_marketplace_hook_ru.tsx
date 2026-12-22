import React, { useState } from "react";

export const FEATURE_ID = "R40-F32";
export const CANONICAL_ROUTE = "/api/v2/open_source_jira_plane/sandboxed-plugin-marketplace-hook-runtime";
export const ALIAS_ROUTE = "/api/v2/r40/plugin-runtime";

export function R40F32Panel({ workspaceSlug }: { workspaceSlug: string }) {
  const [status, setStatus] = useState<string>("idle");
  async function refresh() {
    setStatus("loading");
    const resp = await fetch(CANONICAL_ROUTE, { method: "GET", credentials: "include" });
    setStatus(resp.ok ? "ready" : `error:${resp.status}`);
  }
  return (
    <section data-testid="r40-f32-panel">
      <h2>R40-F32 (sandboxed-plugin-marketplace-hook-runtime) — {workspaceSlug}</h2>
      <button type="button" onClick={refresh}>Load Records</button>
      <p>Status: {status}</p>
    </section>
  );
}
