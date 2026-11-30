"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { LoadingBlock } from "@/components/LoadingBlock";
import { PageHeader } from "@/components/PageHeader";
import { StatusBanner } from "@/components/StatusBanner";
import { apiFetch, MeResponse, unavailableMessage } from "@/lib/api";

type KpiState = {
  totalOrders: number | null;
  revenue: number | null;
  pending: number | null;
  lowStock: number | null;
};

export default function OverviewPage() {
  const [loading, setLoading] = useState(true);
  const [lastRefreshed, setLastRefreshed] = useState<Date | null>(null);
  const [kpis, setKpis] = useState<KpiState>({
    totalOrders: null,
    revenue: null,
    pending: null,
    lowStock: null,
  });
  const [ordersNote, setOrdersNote] = useState<string | null>(null);
  const [me, setMe] = useState<MeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      setLoading(true);
      setError(null);
      try {
        const meRes = await apiFetch<MeResponse>("/me");
        setMe(meRes);
      } catch (e) {
        setError(unavailableMessage(e, "Could not load session profile."));
      }

      try {
        const report = await apiFetch<{
          order_count: number;
          net_revenue: string;
          pending_count: number;
          low_stock_skus: number;
        }>("/admin/reports");
        setKpis({
          totalOrders: report.order_count,
          revenue: Number(report.net_revenue),
          pending: report.pending_count,
          lowStock: report.low_stock_skus,
        });
      } catch (e) {
        setOrdersNote(unavailableMessage(e, "Failed to load reports."));
      }

      setLastRefreshed(new Date());
      setLoading(false);
    })();
  }, []);

  const refreshedLabel = lastRefreshed
    ? lastRefreshed.toLocaleTimeString(undefined, {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      })
    : null;

  return (
    <div className="page">
      <PageHeader
        eyebrow="Overview"
        title={me ? `Hello, ${me.display_name}` : "Operations snapshot"}
        description="Live KPIs from the QuickCart API. Missing M2 routes show friendly placeholders instead of hard failures."
      />
      <StatusBanner error={error} info={ordersNote ?? undefined} />
      {loading ? (
        <LoadingBlock label="Fetching KPIs…" />
      ) : (
        <>
          {refreshedLabel ? (
            <p className="text-xs text-[var(--muted)]">
              Last refreshed <span className="tabular-nums">{refreshedLabel}</span>
            </p>
          ) : null}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard
              href="/orders"
              label="Total orders"
              value={kpis.totalOrders !== null ? String(kpis.totalOrders) : "—"}
              hint="All orders"
            />
            <KpiCard
              href="/orders"
              label="Revenue"
              value={
                kpis.revenue !== null
                  ? `₹${kpis.revenue.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`
                  : "—"
              }
              hint="Delivered totals minus refunds"
            />
            <KpiCard
              href="/orders"
              label="Pending orders"
              value={kpis.pending !== null ? String(kpis.pending) : "—"}
              hint="Not delivered or cancelled"
            />
            <KpiCard
              href="/inventory"
              label="Low stock SKUs"
              value={kpis.lowStock !== null ? String(kpis.lowStock) : "—"}
              hint="On hand at or below reorder"
              accent="lime"
            />
          </div>
        </>
      )}

      <section className="panel p-4">
        <h3 className="text-sm font-semibold text-[var(--ink)]">Quick links</h3>
        <div className="mt-3 flex flex-wrap gap-2">
          <Link href="/orders" className="btn-secondary">
            Order board
          </Link>
          <Link href="/products" className="btn-secondary">
            Catalog
          </Link>
          <Link href="/inventory" className="btn-secondary">
            Stock levels
          </Link>
          <Link href="/ai" className="btn-secondary">
            AI insights
          </Link>
        </div>
      </section>
    </div>
  );
}

function KpiCard({
  href,
  label,
  value,
  hint,
  accent,
}: {
  href: string;
  label: string;
  value: string;
  hint: string;
  accent?: "lime";
}) {
  return (
    <Link href={href} className="kpi-card kpi-card-link group block">
      <p className="kpi-label">{label}</p>
      <p
        className="kpi-value"
        style={accent === "lime" ? { color: "var(--lime)" } : undefined}
      >
        {value}
      </p>
      <p className="kpi-hint">{hint}</p>
      <span className="kpi-card-chevron text-[var(--muted)] group-hover:text-[var(--accent)]">
        →
      </span>
    </Link>
  );
}