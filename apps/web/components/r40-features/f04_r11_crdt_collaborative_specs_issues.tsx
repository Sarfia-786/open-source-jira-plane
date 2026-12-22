import React, { useState } from "react";

export const FEATURE_ID = "R40-F04";
export const CANONICAL_ROUTE = "/open_source_jira_plane/r11-crdt-collaborative-specs-issues";
export const ALIAS_ROUTE = "";

export function R40F04Panel({ workspaceSlug }: { workspaceSlug: string }) {
  const [status, setStatus] = useState<string>("idle");
  async function refresh() {
    setStatus("loading");
    const resp = await fetch(CANONICAL_ROUTE, { method: "GET", credentials: "include" });
    setStatus(resp.ok ? "ready" : `error:${resp.status}`);
  }
  return (
    <section data-testid="r40-f04-panel">
      <h2>R40-F04 (r11-crdt-collaborative-specs-issues) — {workspaceSlug}</h2>
      <button type="button" onClick={refresh}>Load Records</button>
      <p>Status: {status}</p>
    </section>
  );
}
