"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { Badge } from "@/components/Badge";
import { EmptyState } from "@/components/EmptyState";
import { LoadingBlock } from "@/components/LoadingBlock";
import { PageHeader } from "@/components/PageHeader";
import { StatusBanner } from "@/components/StatusBanner";
import {
  apiFetch,
  apiFetchList,
  InventoryMovement,
  InventoryRow,
  StoreRow,
  isEndpointUnavailable,
  unavailableMessage,
} from "@/lib/api";

export default function InventoryPage() {
  const [items, setItems] = useState<InventoryRow[]>([]);
  const [stores, setStores] = useState<StoreRow[]>([]);
  const [lowOnly, setLowOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [storeId, setStoreId] = useState("");
  const [productId, setProductId] = useState("");
  const [delta, setDelta] = useState("1");
  const [reason, setReason] = useState("count");
  const [movements, setMovements] = useState<InventoryMovement[]>([]);
  const [adjusting, setAdjusting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    setInfo(null);
    try {
      const qs = new URLSearchParams({ page: "1", page_size: "200" });
      if (lowOnly) qs.set("low_stock", "true");
      const [page, storeRows] = await Promise.all([
        apiFetchList<InventoryRow>(`/admin/inventory?${qs}`),
        apiFetch<StoreRow[]>("/admin/stores"),
      ]);
      setItems(page.items);
      setStores(storeRows);
      if (!storeId && storeRows[0]?.id) setStoreId(storeRows[0].id);
      if (!productId && page.items[0]?.product_id) setProductId(page.items[0].product_id);
      const moves = await apiFetchList<InventoryMovement>("/admin/inventory/movements?limit=20");
      setMovements(moves.items);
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
  }, [lowOnly, productId, storeId]);

  async function adjust(event: FormEvent) {
    event.preventDefault();
    setAdjusting(true);
    setError(null);
    try {
      await apiFetch("/admin/inventory/adjust", {
        method: "POST",
        body: JSON.stringify({
          store_id: storeId,
          product_id: productId,
          quantity_delta: Number(delta),
          reason,
        }),
      });
      await load();
      setInfo("Stock adjustment saved.");
    } catch (e) {
      setError(unavailableMessage(e, "Could not adjust stock."));
    } finally {
      setAdjusting(false);
    }
  }

  useEffect(() => {
    void load();
  }, [load]);

  const storeCode = new Map(stores.map((store) => [store.id, store.code]));
  const products = new Map<string, InventoryRow>();
  for (const row of items) {
    if (row.product_id && !products.has(row.product_id)) products.set(row.product_id, row);
  }

  return (
    <div className="page">
      <PageHeader
        eyebrow="Stock"
        title="Inventory"
        description="Dark-store on-hand quantities. Uses the admin inventory route when implemented."
      />
      <StatusBanner error={error} info={info} />

      <form className="panel grid gap-3 p-4 sm:grid-cols-5" onSubmit={adjust}>
        <label className="text-sm">
          Store
          <select
            className="mt-1 w-full rounded border px-2 py-1"
            value={storeId}
            onChange={(e) => setStoreId(e.target.value)}
          >
            {stores.map((store) => (
              <option key={store.id} value={store.id}>
                {store.code}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm">
          Product
          <select
            className="mt-1 w-full rounded border px-2 py-1"
            value={productId}
            onChange={(e) => setProductId(e.target.value)}
          >
            {[...products.values()].map((row) => (
              <option key={row.product_id} value={row.product_id}>
                {row.product_name}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm">
          Change
          <input
            className="mt-1 w-full rounded border px-2 py-1"
            value={delta}
            onChange={(e) => setDelta(e.target.value)}
            inputMode="numeric"
          />
        </label>
        <label className="text-sm">
          Reason
          <input
            className="mt-1 w-full rounded border px-2 py-1"
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
        </label>
        <button className="btn-ops self-end" type="submit" disabled={adjusting || !productId}>
          {adjusting ? "Saving…" : "Adjust stock"}
        </button>
      </form>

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
                <th>Store</th>
                <th>Product</th>
                <th>SKU</th>
                <th className="text-right">On hand</th>
                <th className="text-right">Available</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {items.map((row) => {
                const onHand = Number(row.quantity_on_hand ?? row.quantity ?? 0);
                const reorder = Number(row.reorder_level ?? row.reorder_threshold ?? 0);
                const low = row.is_low_stock === true || onHand <= reorder;
                return (
                  <tr key={`${row.store_id ?? "store"}:${row.product_id ?? row.id}`}>
                    <td className="mono text-[var(--muted)]">
                      {row.store_id ? storeCode.get(row.store_id) ?? row.store_id.slice(0, 8) : "—"}
                    </td>
                    <td>{row.product_name ?? row.product_id ?? "—"}</td>
                    <td className="mono text-[var(--muted)]">{row.sku ?? "—"}</td>
                    <td className="mono text-right">{row.quantity_on_hand ?? row.quantity ?? "—"}</td>
                    <td className="mono text-right">{row.available ?? row.reserved_quantity ?? "0"}</td>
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

      {movements.length > 0 && (
        <section className="panel p-4">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-[var(--muted)]">
            Recent movements
          </h2>
          <ul className="space-y-2 text-sm">
            {movements.map((row) => (
              <li key={row.id}>
                {row.product_name}: {row.quantity_delta > 0 ? "+" : ""}
                {row.quantity_delta} ({row.reason})
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}