import React, { useState } from "react";

export const FEATURE_ID = "R40-F65";
export const CANONICAL_ROUTE = "/api/v2/open_source_jira_plane/immutable-field-level-audit-log-s3-r2-worm-sink";
export const ALIAS_ROUTE = "/api/v2/r40/worm-audit-log";

export function R40F65Panel({ workspaceSlug }: { workspaceSlug: string }) {
  const [status, setStatus] = useState<string>("idle");
  async function refresh() {
    setStatus("loading");
    const resp = await fetch(CANONICAL_ROUTE, { method: "GET", credentials: "include" });
    setStatus(resp.ok ? "ready" : `error:${resp.status}`);
  }
  return (
    <section data-testid="r40-f65-panel">
      <h2>R40-F65 (immutable-field-level-audit-log-s3-r2-worm-sink) — {workspaceSlug}</h2>
      <button type="button" onClick={refresh}>Load Records</button>
      <p>Status: {status}</p>
    </section>
  );
}
