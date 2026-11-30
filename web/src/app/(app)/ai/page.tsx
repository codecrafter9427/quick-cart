"use client";

import { useCallback, useMemo, useState } from "react";
import { LoadingBlock } from "@/components/LoadingBlock";
import { PageHeader } from "@/components/PageHeader";
import { StatusBanner } from "@/components/StatusBanner";
import {
  AiInsightResponse,
  isEndpointUnavailable,
  postAi,
  unavailableMessage,
} from "@/lib/api";

type InsightDef = {
  id: string;
  label: string;
  title: string;
  description: string;
};

const INSIGHTS: InsightDef[] = [
  {
    id: "demand-insights",
    label: "Demand",
    title: "Demand insights",
    description: "Forecast-style signals from recent order and browse patterns.",
  },
  {
    id: "sales-summary",
    label: "Sales",
    title: "Sales summary",
    description: "Narrative rollup of revenue, basket size, and category mix.",
  },
  {
    id: "low-stock",
    label: "Low stock",
    title: "Low stock analysis",
    description: "SKUs at risk of stockout with suggested prioritization.",
  },
  {
    id: "product-performance",
    label: "Performance",
    title: "Product performance",
    description: "Winners, laggards, and attach-rate highlights across the catalog.",
  },
  {
    id: "replenishment-draft",
    label: "Replenishment draft",
    title: "Replenishment draft",
    description: "Suggested purchase or transfer quantities — draft only.",
  },
  {
    id: "delivery-workload",
    label: "Delivery workload",
    title: "Delivery workload",
    description: "Partner capacity vs. open routes and SLA pressure.",
  },
  {
    id: "ops-bottlenecks",
    label: "Bottlenecks",
    title: "Ops bottlenecks",
    description: "Picking, packing, and dispatch friction points in the dark store.",
  },
];

type InsightRunState = {
  loading: boolean;
  data: AiInsightResponse | null;
  error: string | null;
  info: string | null;
};

const emptyRun = (): InsightRunState => ({
  loading: false,
  data: null,
  error: null,
  info: null,
});

function sourceLabel(source: unknown): string {
  if (typeof source === "string") return source;
  if (source === null || source === undefined) return "—";
  try {
    return JSON.stringify(source);
  } catch {
    return String(source);
  }
}

function ResultBody({ result }: { result: unknown }) {
  const pretty = useMemo(() => {
    if (result === null || result === undefined) {
      return { kind: "empty" as const };
    }
    if (typeof result !== "object") {
      return { kind: "scalar" as const, text: String(result) };
    }
    if (Array.isArray(result) && result.every((row) => row && typeof row === "object")) {
      const keys = new Set<string>();
      for (const row of result) {
        if (row && typeof row === "object") {
          Object.keys(row as object).forEach((k) => keys.add(k));
        }
      }
      const columns = [...keys].slice(0, 8);
      if (columns.length > 0 && result.length <= 50) {
        return { kind: "table" as const, columns, rows: result as Record<string, unknown>[] };
      }
    }
    return {
      kind: "json" as const,
      text: JSON.stringify(result, null, 2),
    };
  }, [result]);

  if (pretty.kind === "empty") {
    return (
      <p className="text-sm text-[var(--muted)]">No structured result returned.</p>
    );
  }

  if (pretty.kind === "scalar") {
    return (
      <p className="text-sm font-medium text-[var(--ink)]">{pretty.text}</p>
    );
  }

  if (pretty.kind === "table") {
    return (
      <div className="table-wrap">
        <table className="data-table min-w-[480px]">
          <thead>
            <tr>
              {pretty.columns.map((col) => (
                <th key={col}>{col.replace(/_/g, " ")}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {pretty.rows.map((row, i) => (
              <tr key={i}>
                {pretty.columns.map((col) => (
                  <td key={col} className="mono text-xs">
                    {row[col] === null || row[col] === undefined
                      ? "—"
                      : typeof row[col] === "object"
                        ? JSON.stringify(row[col])
                        : String(row[col])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }

  return (
    <pre className="max-h-[420px] overflow-auto rounded-[var(--radius-sm)] border border-[var(--border)] bg-[var(--surface)]/40 p-3 font-mono text-xs leading-relaxed text-[var(--ink)]">
      {pretty.text}
    </pre>
  );
}

export default function AiConsolePage() {
  const [activeId, setActiveId] = useState(INSIGHTS[0]?.id ?? "demand-insights");
  const [runs, setRuns] = useState<Record<string, InsightRunState>>({});

  const active = INSIGHTS.find((i) => i.id === activeId) ?? INSIGHTS[0];
  const run = runs[activeId] ?? emptyRun();

  const setRun = useCallback((id: string, patch: Partial<InsightRunState>) => {
    setRuns((prev) => ({
      ...prev,
      [id]: { ...(prev[id] ?? emptyRun()), ...patch },
    }));
  }, []);

  async function handleRun() {
    if (!active) return;
    setRun(active.id, { loading: true, error: null, info: null, data: null });
    try {
      const data = await postAi(active.id);
      setRun(active.id, { loading: false, data, error: null, info: null });
    } catch (e) {
      if (isEndpointUnavailable(e)) {
        setRun(active.id, {
          loading: false,
          data: null,
          error: null,
          info: `POST /ai/${active.id} is not available yet (404/501). Run again when the M4 AI routes ship.`,
        });
      } else {
        setRun(active.id, {
          loading: false,
          data: null,
          error: unavailableMessage(e, "Failed to run insight."),
          info: null,
        });
      }
    }
  }

  return (
    <div className="page">
      <PageHeader
        eyebrow="Intelligence"
        title="AI ops console"
        description="On-demand admin insights against POST /api/v1/ai/*. Each run is read-only unless you approve downstream actions separately."
        actions={
          <button
            type="button"
            className="btn-primary"
            disabled={run.loading}
            onClick={() => void handleRun()}
          >
            {run.loading ? "Running…" : "Run insight"}
          </button>
        }
      />

      <div className="panel p-2">
        <div
          className="flex flex-wrap gap-1"
          role="tablist"
          aria-label="AI insight types"
        >
          {INSIGHTS.map((item) => {
            const selected = item.id === activeId;
            return (
              <button
                key={item.id}
                type="button"
                role="tab"
                aria-selected={selected}
                className={
                  selected
                    ? "rounded-[var(--radius-sm)] bg-[var(--accent-soft)] px-3 py-2 text-sm font-medium text-[var(--accent)]"
                    : "rounded-[var(--radius-sm)] px-3 py-2 text-sm text-[var(--ink)] hover:bg-[var(--surface)]"
                }
                onClick={() => setActiveId(item.id)}
              >
                {item.label}
              </button>
            );
          })}
        </div>
      </div>

      {active ? (
        <div className="panel space-y-4 p-5">
          <div>
            <h3 className="text-lg font-semibold text-[var(--ink)]">{active.title}</h3>
            <p className="mt-1 text-sm text-[var(--muted)]">{active.description}</p>
            <p className="mt-2 font-mono text-xs text-[var(--muted)]">
              POST /api/v1/ai/{active.id}
            </p>
          </div>

          <StatusBanner error={run.error} info={run.info} />

          {run.loading ? <LoadingBlock /> : null}

          {!run.loading && run.data ? (
            <div className="space-y-4">
              {run.data.requires_confirmation ? (
                <p
                  role="status"
                  className="rounded-[var(--radius-sm)] border border-[var(--warn)]/35 bg-[var(--warn-soft)] px-3 py-2.5 text-sm font-medium text-[var(--warn)]"
                >
                  Draft only — AI cannot change inventory or orders. Human approval
                  required.
                </p>
              ) : null}

              <section>
                <h4 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[var(--muted)]">
                  Explanation
                </h4>
                <p className="mt-2 text-base leading-relaxed text-[var(--ink)]">
                  {run.data.explanation?.trim()
                    ? run.data.explanation
                    : "No explanation text returned."}
                </p>
              </section>

              <section>
                <h4 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[var(--muted)]">
                  Result
                </h4>
                <div className="mt-2">
                  <ResultBody result={run.data.result} />
                </div>
              </section>

              <section>
                <h4 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[var(--muted)]">
                  Sources
                </h4>
                {run.data.sources?.length ? (
                  <ul className="mt-2 list-inside list-disc space-y-1 text-sm text-[var(--ink)]">
                    {run.data.sources.map((src, idx) => (
                      <li key={idx} className="marker:text-[var(--accent)]">
                        {sourceLabel(src)}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-2 text-sm text-[var(--muted)]">No sources listed.</p>
                )}
              </section>
            </div>
          ) : null}

          {!run.loading && !run.data && !run.error && !run.info ? (
            <p className="text-sm text-[var(--muted)]">
              Choose an insight above and click <strong className="font-medium">Run insight</strong>{" "}
              to fetch a fresh analysis from the API.
            </p>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}