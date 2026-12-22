import React, { useState } from "react";

export const FEATURE_ID = "R40-F22";
export const CANONICAL_ROUTE = "/api/v2/open_source_jira_plane/r11-crdt-multiplayer-co-editing-presence";
export const ALIAS_ROUTE = "/api/v2/r40/crdt-presence";

export function R40F22Panel({ workspaceSlug }: { workspaceSlug: string }) {
  const [status, setStatus] = useState<string>("idle");
  async function refresh() {
    setStatus("loading");
    const resp = await fetch(CANONICAL_ROUTE, { method: "GET", credentials: "include" });
    setStatus(resp.ok ? "ready" : `error:${resp.status}`);
  }
  return (
    <section data-testid="r40-f22-panel">
      <h2>R40-F22 (r11-crdt-multiplayer-co-editing-presence) — {workspaceSlug}</h2>
      <button type="button" onClick={refresh}>Load Records</button>
      <p>Status: {status}</p>
    </section>
  );
}
