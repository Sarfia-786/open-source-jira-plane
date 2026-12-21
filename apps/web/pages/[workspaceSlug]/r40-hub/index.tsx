import { Component, ReactElement, Suspense, useMemo, useState } from "react";
import { AppLayout } from "layouts/app-layout";
import { SidebarHamburgerToggle } from "components/core/sidebar/sidebar-menu-hamburger-toggle";
import { panelFor, useFeatureAccess } from "components/r40-features/registry";
import { PageWithLayout } from "lib/types";
import { Link, useParams, useSearchParams } from "react-router";
import { ArrowRight, Layers, Search } from "lucide-react";

const workspaceRouteModules = import.meta.glob("../*/index.tsx");

interface R40BatchCard {
  readonly id: string;
  readonly batchLabel: string;
  readonly range: string;
  readonly title: string;
  readonly description: string;
  readonly pathSegment: string;
  readonly features: readonly string[];
}

const R40_BATCH_CARDS: readonly R40BatchCard[] = [
  {
    id: "batch-01",
    batchLabel: "Batch 01",
    range: "R40-F01..R40-F05",
    title: "Core Quality, ReBAC, Autonomous PR, CRDT & Local Sync",
    description:
      "Test suite expansion, fine-grained ReBAC permissions, issue-to-PR dispatch, CRDT specs, and local-first IndexedDB sync.",
    pathSegment: "r40-control-plane",
    features: ["R40-F01", "R40-F02", "R40-F03", "R40-F04", "R40-F05"],
  },
  {
    id: "batch-02",
    batchLabel: "Batch 02",
    range: "R40-F06..R40-F10",
    title: "Two-Way Sync, ARR Intake, MCP Control, AuthZed & AI Router",
    description:
      "Bidirectional GitHub/GitLab/Linear sync, ARR-weighted roadmap intake, MCP control server, tenant isolation, and DLP AI routing.",
    pathSegment: "r40-batch2",
    features: ["R40-F06", "R40-F07", "R40-F08", "R40-F09", "R40-F10"],
  },
  {
    id: "batch-03",
    batchLabel: "Batch 03",
    range: "R40-F11..R40-F15",
    title: "Telemetry, MCP Tool Schemas, CloudEvents, Hybrid Search & CI",
    description:
      "OTel telemetry and metering, typed MCP tool contracts, CloudEvents durable workflow bridge, hybrid RRF search, and CI regression suite.",
    pathSegment: "r40-batch3",
    features: ["R40-F11", "R40-F12", "R40-F13", "R40-F14", "R40-F15"],
  },
  {
    id: "batch-04",
    batchLabel: "Batch 04",
    range: "R40-F16..R40-F20",
    title: "Batch 04 Control Plane",
    description:
      "Unified CRUD, health probes, optimistic locking, and audit ledger inspection for features R40-F16 through R40-F20.",
    pathSegment: "r40-batch4",
    features: ["R40-F16", "R40-F17", "R40-F18", "R40-F19", "R40-F20"],
  },
  {
    id: "batch-05",
    batchLabel: "Batch 05",
    range: "R40-F21..R40-F25",
    title: "Batch 05 Control Plane",
    description:
      "Unified CRUD, health probes, optimistic locking, and audit ledger inspection for features R40-F21 through R40-F25.",
    pathSegment: "r40-batch5",
    features: ["R40-F21", "R40-F22", "R40-F23", "R40-F24", "R40-F25"],
  },
  {
    id: "batch-06",
    batchLabel: "Batch 06",
    range: "R40-F26..R40-F30",
    title: "Email Edge, SSO/SCIM, LightRAG, Voice TTS & Neural OCR",
    description:
      "Branded email edge and inbound replies, SSO/SAML/OIDC/SCIM audit log, LightRAG multi-hop enrichment, multilingual TTS/voice commands, and OCR ingestion.",
    pathSegment: "r40-batch6",
    features: ["R40-F26", "R40-F27", "R40-F28", "R40-F29", "R40-F30"],
  },
  {
    id: "batch-07",
    batchLabel: "Batch 07",
    range: "R40-F31..R40-F35",
    title: "Sovereign Deploy, Plugin Runtime, i18n/RTL, Offline PWA & Agent v2",
    description:
      "Air-gapped sovereign Docker/Helm bundle, sandboxed plugin runtime, i18n/RTL regional compliance, offline-first PWA sync cursors, and autonomous domain agent v2.",
    pathSegment: "r40-batch7",
    features: ["R40-F31", "R40-F32", "R40-F33", "R40-F34", "R40-F35"],
  },
  {
    id: "batch-08",
    batchLabel: "Batch 08",
    range: "R40-F36..R40-F40",
    title: "Multi-Region, Federation, Standalone Web/Desktop & Wave 2 Integration",
    description:
      "Active-active multi-region geo-replication, cross-org federated sharing, standalone L1 web & native Tauri desktop apps, and Wave 2 Kestrel platform integration.",
    pathSegment: "r40-batch8",
    features: ["R40-F36", "R40-F37", "R40-F38", "R40-F39", "R40-F40"],
  },
  {
    id: "batch-09",
    batchLabel: "Batch 09",
    range: "R40-F41..R40-F45",
    title: "Spec Decomposer, Dupe Clusterer, R11 Swarm, Scope Creep & Lineage",
    description:
      "AI spec-to-epic decomposer, duplicate issue clusterer, R11 coding-swarm budget gate, PR scope-creep detector, and root-cause regression lineage.",
    pathSegment: "r40-batch9",
    features: ["R40-F41", "R40-F42", "R40-F43", "R40-F44", "R40-F45"],
  },
  {
    id: "batch-10",
    batchLabel: "Batch 10",
    range: "R40-F46..R40-F50",
    title: "Meeting Extractor, Backlog Entropy, PlaneQL, Blast Radius & Calibrator",
    description:
      "Meeting-to-action-item extractor, backlog entropy scorer, NL PlaneQL compiler, Tarjan SCC blast-radius analyzer, and AI velocity calibrator.",
    pathSegment: "r40-batch10",
    features: ["R40-F46", "R40-F47", "R40-F48", "R40-F49", "R40-F50"],
  },
  {
    id: "batch-11",
    batchLabel: "Batch 11",
    range: "R40-F51..R40-F55",
    title: "Monte-Carlo Forecast, Capacity Guardrail, Release Gate, SemVer & Flags",
    description:
      "Probabilistic Monte-Carlo sprint forecaster, OOO capacity/burnout guardrail, release-train freeze gatekeeper, SemVer changelog publisher, and feature-flag issue coupler.",
    pathSegment: "r40-batch11",
    features: ["R40-F51", "R40-F52", "R40-F53", "R40-F54", "R40-F55"],
  },
  {
    id: "batch-12",
    batchLabel: "Batch 12",
    range: "R40-F56..R40-F60",
    title: "Multi-Repo Rollup, Incident Fast-Track, Gantt, Rollover & DORA",
    description:
      "Multi-repo epic rollup tracker, incident-to-hotfix SLA lane, CPM dependency Gantt simulator, cycle rollover taxonomy, and native DORA metrics telemetry engine.",
    pathSegment: "r40-batch12",
    features: ["R40-F56", "R40-F57", "R40-F58", "R40-F59", "R40-F60"],
  },
  {
    id: "batch-13",
    batchLabel: "Batch 13",
    range: "R40-F61..R40-F65",
    title: "R40 Batch 13 — Governance, Compliance & Audit (F61–F65)",
    pathSegment: "r40-batch13",
    features: ["R40-F61", "R40-F62", "R40-F63", "R40-F64", "R40-F65"],
    description:
      "Multi-stage transition approval & dual-signoff, SOC2/ISO-27001 change-management evidence exporter, external agency vendor sub-workspace, R&D capitalization (ASC 350-40) & SR&ED ledger, and immutable WORM audit log.",
  },
  {
    id: "batch-14",
    batchLabel: "Batch 14",
    range: "R40-F66..R40-F70",
    title: "R40 Batch 14 — Migration, Sovereign & Access Control (F66–F70)",
    pathSegment: "r40-batch14",
    features: ["R40-F66", "R40-F67", "R40-F68", "R40-F69", "R40-F70"],
    description:
      "Shadow-sync migrator, custom work-item state machine, air-gapped sovereign Helm/Postgres partitioning, public intake voting portal, and ReBAC issue/field ACLs.",
  },
  {
    id: "batch-15",
    batchLabel: "Batch 15",
    range: "R40-F71..R40-F75",
    title: "R40 Batch 15 — MCP Vault, Support, Offline & OKRs (F71–F75)",
    pathSegment: "r40-batch15",
    features: ["R40-F71", "R40-F72", "R40-F73", "R40-F74", "R40-F75"],
    description:
      "Native engineering MCP server & scoped token vault, bidirectional Chatwoot bridge, local-first IndexedDB+CRDT offline sync, Git preview badges, and executive portfolio OKR rollup.",
  },
  {
    id: "batch-16",
    batchLabel: "Batch 16",
    range: "R40-F76..R40-F80",
    title: "R40 Batch 16 — Automation, Benchmarks & Autonomous AI (F76–F80)",
    pathSegment: "r40-batch16",
    features: ["R40-F76", "R40-F77", "R40-F78", "R40-F79", "R40-F80"],
    description:
      "Event-driven R03 webhook/DLQ bus, tech-debt & code-churn hotspot overlay, k-anonymized DORA benchmarks, open-weight AI model research router, and autonomous NL AI execution.",
  },
] as const;

class PanelBoundary extends Component<{ children: ReactElement }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? (
      <p role="alert">
        This feature could not load.{" "}
        <button type="button" onClick={() => window.location.reload()}>
          Reload
        </button>
      </p>
    ) : (
      this.props.children
    );
  }
}

const WorkspaceR40HubPage: PageWithLayout = () => {
  const { workspaceSlug } = useParams<{ workspaceSlug: string }>();
  return workspaceSlug ? <Roadmap key={workspaceSlug} slug={workspaceSlug} /> : null;
};

WorkspaceR40HubPage.getLayout = (page: ReactElement) => (
  <AppLayout
    header={
      <div className="flex items-center gap-3 border-b border-custom-border-200 p-4">
        <SidebarHamburgerToggle /> Feature roadmap
      </div>
    }
  >
    {page}
  </AppLayout>
);

export default WorkspaceR40HubPage;

function Roadmap({ slug }: { slug: string }) {
  const { access, features, retry } = useFeatureAccess(slug);
  const [params] = useSearchParams();
  const selected = params.get("feature");
  const Panel = selected && panelFor(selected, features);
  const [query, setQuery] = useState("");

  const filteredBatches = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    if (!normalized) {
      return R40_BATCH_CARDS;
    }
    return R40_BATCH_CARDS.filter((batch) => {
      const haystack = [
        batch.batchLabel,
        batch.range,
        batch.title,
        batch.description,
        batch.pathSegment,
        ...batch.features,
      ]
        .join(" ")
        .toLowerCase();
      return haystack.includes(normalized);
    });
  }, [query]);

  const basePath = `/${encodeURIComponent(slug)}`;
  if (access === "loading")
    return (
      <p className="p-6" role="status">
        Checking workspace access…
      </p>
    );
  if (access === "denied")
    return (
      <p className="p-6" role="alert">
        Only members of this workspace can view the roadmap.
      </p>
    );
  if (access === "error")
    return (
      <div className="space-y-3 p-6" role="alert">
        <p>Could not load the roadmap.</p>
        <button type="button" className="rounded bg-custom-primary-100 px-4 py-2 text-white" onClick={retry}>
          Try again
        </button>
      </div>
    );

  return (
    <div className="min-h-full bg-slate-50 px-6 py-8 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <div className="mx-auto max-w-6xl space-y-6">
        <header className="flex flex-col gap-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <div className="flex items-center gap-2 text-sm font-medium text-indigo-600 dark:text-indigo-400">
              <Layers className="h-4 w-4" />
              <span>
                {slug} · {access}
              </span>
            </div>
            <h1 className="text-2xl font-semibold tracking-tight">Feature roadmap</h1>
            <p className="text-sm text-slate-600 dark:text-slate-400">
              Search all 80 planned features. You can open a group once it is available in this workspace.
            </p>
          </div>
          <div className="relative w-full sm:w-72">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Filter batch or feature (e.g. F14)..."
              aria-label="Search planned features"
              className="w-full rounded-lg border border-slate-300 bg-slate-50 py-2 pl-9 pr-3 text-sm text-slate-900 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            />
          </div>
        </header>

        {selected && (
          <section className="space-y-3 rounded-xl bg-custom-background-100 p-5">
            <Link to={basePath + "/r40-hub"}>Back to roadmap</Link>
            {Panel ? (
              <PanelBoundary key={selected}>
                <Suspense fallback={<p role="status">Loading feature…</p>}>
                  <Panel workspaceSlug={slug} />
                </Suspense>
              </PanelBoundary>
            ) : (
              <p role="alert">This feature is unavailable in this workspace.</p>
            )}
          </section>
        )}
        {filteredBatches.length === 0 ? (
          <section
            role="status"
            className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-400"
          >
            No features match &ldquo;{query.trim()}&rdquo;.
          </section>
        ) : (
          <section className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {filteredBatches.map((batch) => {
              const targetHref = `${basePath}/${batch.pathSegment}`;
              const available = `../${batch.pathSegment}/index.tsx` in workspaceRouteModules;
              return (
                <article
                  key={batch.id}
                  className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
                >
                  <div className="space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300">
                        {batch.batchLabel}
                      </span>
                      <span className="font-mono text-xs text-slate-500 dark:text-slate-400">{batch.range}</span>
                    </div>
                    <h2 className="text-base font-semibold text-slate-900 group-hover:text-indigo-600 dark:text-slate-100 dark:group-hover:text-indigo-400">
                      {batch.title}
                    </h2>
                    <p className="text-sm text-slate-600 dark:text-slate-400">{batch.description}</p>
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {batch.features.map((featureCode) =>
                        panelFor(featureCode, features) ? (
                          <Link key={featureCode} className="underline" to={`?feature=${featureCode}`}>
                            {featureCode}
                          </Link>
                        ) : (
                          <span
                            key={featureCode}
                            className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-mono text-[11px] text-slate-600 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-300"
                          >
                            {featureCode}
                          </span>
                        )
                      )}
                    </div>
                  </div>
                  <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-3 text-xs font-medium text-slate-500 dark:border-slate-800 dark:text-slate-400">
                    {available ? (
                      <Link
                        to={targetHref}
                        className="inline-flex items-center gap-2 text-indigo-600 dark:text-indigo-400"
                      >
                        Open {batch.batchLabel}
                        <ArrowRight aria-hidden="true" className="h-4 w-4" />
                      </Link>
                    ) : (
                      <span>Not available in this deployment</span>
                    )}
                  </div>
                </article>
              );
            })}
          </section>
        )}
      </div>
    </div>
  );
}
