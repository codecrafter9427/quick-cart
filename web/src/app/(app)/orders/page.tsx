"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Badge, orderStatusTone } from "@/components/Badge";
import { EmptyState } from "@/components/EmptyState";
import { LoadingBlock } from "@/components/LoadingBlock";
import { PageHeader } from "@/components/PageHeader";
import { StatusBanner } from "@/components/StatusBanner";
import {
  apiFetchList,
  isEndpointUnavailable,
  OrderSummary,
  orderTotal,
  unavailableMessage,
} from "@/lib/api";

const STATUS_FILTERS = [
  { value: "", label: "All statuses" },
  { value: "pending", label: "Pending" },
  { value: "confirmed", label: "Confirmed" },
  { value: "picking", label: "Picking" },
  { value: "packed", label: "Packed" },
  { value: "assigned", label: "Assigned" },
  { value: "preparing", label: "Preparing" },
  { value: "out_for_delivery", label: "Out for delivery" },
  { value: "delivered", label: "Delivered" },
  { value: "cancelled", label: "Cancelled" },
];

export default function OrdersPage() {
  const [items, setItems] = useState<OrderSummary[]>([]);
  const [status, setStatus] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    setInfo(null);
    try {
      const qs = new URLSearchParams({ page: "1", page_size: "100" });
      if (status) qs.set("status", status);
      const page = await apiFetchList<OrderSummary>(`/orders?${qs}`);
      setItems(page.items);
    } catch (e) {
      if (isEndpointUnavailable(e)) {
        setInfo("GET /orders is not available yet. Order board will activate with M2.");
        setItems([]);
      } else {
        setError(unavailableMessage(e, "Failed to load orders."));
      }
    } finally {
      setLoading(false);
    }
  }, [status]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="page">
      <PageHeader
        eyebrow="Fulfillment"
        title="Orders"
        description="Admin order list with status filter. Requires a bearer token from demo login."
      />
      <StatusBanner error={error} info={info} />

      <div className="panel flex flex-wrap items-end gap-3 p-4">
        <label className="label">
          <span>Status</span>
          <select
            className="input min-w-[12rem]"
            value={status}
            onChange={(e) => setStatus(e.target.value)}
          >
            {STATUS_FILTERS.map((f) => (
              <option key={f.value || "all"} value={f.value}>
                {f.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      {loading ? (
        <LoadingBlock />
      ) : items.length === 0 ? (
        <EmptyState
          title="No orders"
          description={info ?? "No orders match this filter."}
        />
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Order</th>
                <th>Customer</th>
                <th>Status</th>
                <th className="text-right">Total</th>
                <th>Placed</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {items.map((o) => (
                <tr key={o.id}>
                  <td className="mono font-medium">
                    {o.order_number ?? o.id.slice(0, 8)}
                  </td>
                  <td>{o.customer_name ?? "—"}</td>
                  <td>
                    <Badge tone={orderStatusTone(o.status)}>{o.status}</Badge>
                  </td>
                  <td className="mono text-right">
                    ₹{orderTotal(o).toLocaleString("en-IN", { maximumFractionDigits: 2 })}
                  </td>
                  <td className="text-[var(--muted)] text-xs">
                    {(o.placed_at ?? o.created_at)
                      ? new Date(o.placed_at ?? o.created_at!).toLocaleString()
                      : "—"}
                  </td>
                  <td className="text-right">
                    <Link href={`/orders/${o.id}`} className="btn-ghost py-1 text-xs">
                      Open
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}