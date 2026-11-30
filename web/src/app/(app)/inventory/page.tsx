"use client";

import { useCallback, useEffect, useState } from "react";
import { Badge } from "@/components/Badge";
import { EmptyState } from "@/components/EmptyState";
import { LoadingBlock } from "@/components/LoadingBlock";
import { PageHeader } from "@/components/PageHeader";
import { StatusBanner } from "@/components/StatusBanner";
import {
  apiFetchList,
  InventoryRow,
  isEndpointUnavailable,
  unavailableMessage,
} from "@/lib/api";

export default function InventoryPage() {
  const [items, setItems] = useState<InventoryRow[]>([]);
  const [lowOnly, setLowOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    setInfo(null);
    try {
      const qs = new URLSearchParams({ page: "1", page_size: "200" });
      if (lowOnly) qs.set("low_stock", "true");
      const page = await apiFetchList<InventoryRow>(`/admin/inventory?${qs}`);
      setItems(page.items);
    } catch (e) {
      if (isEndpointUnavailable(e)) {
        setInfo("GET /admin/inventory is not available yet.");
        setItems([]);
      } else {
        setError(unavailableMessage(e, "Failed to load inventory."));
      }
    } finally {
      setLoading(false);
    }
  }, [lowOnly]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="page">
      <PageHeader
        eyebrow="Stock"
        title="Inventory"
        description="Dark-store on-hand quantities. Uses the admin inventory route when implemented."
      />
      <StatusBanner error={error} info={info} />

      <div className="panel flex flex-wrap items-center gap-3 p-4">
        <label className="inline-flex items-center gap-2 text-sm text-[var(--ink)]">
          <input
            type="checkbox"
            checked={lowOnly}
            onChange={(e) => setLowOnly(e.target.checked)}
            className="h-4 w-4 accent-[var(--accent)]"
          />
          Low stock only
        </label>
      </div>

      {loading ? (
        <LoadingBlock />
      ) : items.length === 0 ? (
        <EmptyState
          title="No inventory rows"
          description={info ?? "Nothing returned for this filter."}
        />
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Product</th>
                <th>SKU</th>
                <th className="text-right">On hand</th>
                <th className="text-right">Reserved</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {items.map((row) => {
                const low =
                  row.is_low_stock === true ||
                  Number(row.quantity ?? 0) <= Number(row.reorder_threshold ?? 0);
                return (
                  <tr key={row.id}>
                    <td>{row.product_name ?? row.product_id ?? "—"}</td>
                    <td className="mono text-[var(--muted)]">{row.sku ?? "—"}</td>
                    <td className="mono text-right">{row.quantity ?? "—"}</td>
                    <td className="mono text-right">{row.reserved_quantity ?? "0"}</td>
                    <td>
                      {low ? (
                        <Badge tone="warn">Low</Badge>
                      ) : (
                        <Badge tone="ok">OK</Badge>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}