import React, { useState } from "react";

export const FEATURE_ID = "R40-F16";
export const CANONICAL_ROUTE = "/api/v2/open_source_jira_plane/frozen-v1-0-openapi-grpc-typed-client-sdks";
export const ALIAS_ROUTE = "/api/v2/r40/frozen-sdk-v1";

export function R40F16Panel({ workspaceSlug }: { workspaceSlug: string }) {
  const [status, setStatus] = useState<string>("idle");
  async function refresh() {
    setStatus("loading");
    const resp = await fetch(CANONICAL_ROUTE, { method: "GET", credentials: "include" });
    setStatus(resp.ok ? "ready" : `error:${resp.status}`);
  }
  return (
    <section data-testid="r40-f16-panel">
      <h2>R40-F16 (frozen-v1-0-openapi-grpc-typed-client-sdks) — {workspaceSlug}</h2>
      <button type="button" onClick={refresh}>Load Records</button>
      <p>Status: {status}</p>
    </section>
  );
}
