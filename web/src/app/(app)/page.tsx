"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { LoadingBlock } from "@/components/LoadingBlock";
import { PageHeader } from "@/components/PageHeader";
import { StatusBanner } from "@/components/StatusBanner";
import {
  apiFetch,
  apiFetchList,
  InventoryRow,
  isEndpointUnavailable,
  isPendingOrder,
  isRevenueOrder,
  MeResponse,
  OrderSummary,
  orderTotal,
  unavailableMessage,
} from "@/lib/api";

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
  const [inventoryNote, setInventoryNote] = useState<string | null>(null);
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

      let orders: OrderSummary[] = [];
      try {
        const page = await apiFetchList<OrderSummary>("/orders?page=1&page_size=200");
        orders = page.items;
        const totalFromApi =
          typeof page.total === "number"
            ? page.total
            : Number.parseInt(String(page.total ?? ""), 10);
        const totalOrders = Number.isFinite(totalFromApi) && totalFromApi > 0
          ? totalFromApi
          : orders.length;
        setKpis((k) => ({
          ...k,
          totalOrders,
          revenue: orders
            .filter((o) => isRevenueOrder(o.status))
            .reduce((sum, o) => sum + orderTotal(o), 0),
          pending: orders.filter((o) => isPendingOrder(o.status)).length,
        }));
      } catch (e) {
        if (isEndpointUnavailable(e)) {
          setOrdersNote(
            "Orders API is not available yet (404/501). KPIs will populate when M2 endpoints ship.",
          );
        } else {
          setOrdersNote(unavailableMessage(e, "Failed to load orders."));
        }
      }

      try {
        const inv = await apiFetchList<InventoryRow>("/admin/inventory?page=1&page_size=500");
        const low = inv.items.filter(
          (row) =>
            row.is_low_stock === true ||
            (row.reorder_threshold !== undefined &&
              Number(row.quantity ?? 0) <= Number(row.reorder_threshold ?? 0)),
        ).length;
        setKpis((k) => ({ ...k, lowStock: low }));
      } catch (e) {
        if (isEndpointUnavailable(e)) {
          setInventoryNote("Inventory admin API not wired yet — low-stock count unavailable.");
        } else {
          setInventoryNote(unavailableMessage(e, "Failed to load inventory."));
        }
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
      {inventoryNote ? <StatusBanner info={inventoryNote} /> : null}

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
              hint={ordersNote ? "Awaiting /orders" : "All orders in sample window"}
            />
            <KpiCard
              href="/orders"
              label="Revenue"
              value={
                kpis.revenue !== null
                  ? `₹${kpis.revenue.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`
                  : "—"
              }
              hint="Delivered / captured totals"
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
              hint={inventoryNote ? "Inventory API pending" : "From /admin/inventory"}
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