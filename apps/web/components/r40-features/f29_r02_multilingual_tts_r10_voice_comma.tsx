import React, { useState } from "react";

export const FEATURE_ID = "R40-F29";
export const CANONICAL_ROUTE = "/api/v2/open_source_jira_plane/r02-multilingual-tts-r10-voice-command-mode";
export const ALIAS_ROUTE = "/api/v2/r40/voice-tts";

export function R40F29Panel({ workspaceSlug }: { workspaceSlug: string }) {
  const [status, setStatus] = useState<string>("idle");
  async function refresh() {
    setStatus("loading");
    const resp = await fetch(CANONICAL_ROUTE, { method: "GET", credentials: "include" });
    setStatus(resp.ok ? "ready" : `error:${resp.status}`);
  }
  return (
    <section data-testid="r40-f29-panel">
      <h2>R40-F29 (r02-multilingual-tts-r10-voice-command-mode) — {workspaceSlug}</h2>
      <button type="button" onClick={refresh}>Load Records</button>
      <p>Status: {status}</p>
    </section>
  );
}
