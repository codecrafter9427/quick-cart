"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Badge } from "@/components/Badge";
import { EmptyState } from "@/components/EmptyState";
import { LoadingBlock } from "@/components/LoadingBlock";
import { PageHeader } from "@/components/PageHeader";
import { StatusBanner } from "@/components/StatusBanner";
import {
  apiFetch,
  apiFetchList,
  DeliveryAssignment,
  formatStatusLabel,
  isEndpointUnavailable,
  unavailableMessage,
} from "@/lib/api";

function assignmentTone(status: string): "ok" | "warn" | "danger" | "info" | "neutral" {
  const s = status.toLowerCase();
  if (s === "completed") return "ok";
  if (s === "rejected" || s === "failed") return "danger";
  if (s === "offered") return "warn";
  if (s === "accepted" || s === "in_progress") return "info";
  return "neutral";
}

export default function DeliveriesPage() {
  const [items, setItems] = useState<DeliveryAssignment[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [reasons, setReasons] = useState<Record<string, string>>({});

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    setInfo(null);
    try {
      const qs = new URLSearchParams({ page: "1", page_size: "100" });
      const page = await apiFetchList<DeliveryAssignment>(`/admin/deliveries?${qs}`);
      setItems(page.items);
    } catch (e) {
      if (isEndpointUnavailable(e)) {
        setInfo("GET /admin/deliveries is not available yet.");
        setItems([]);
      } else {
        setError(unavailableMessage(e, "Failed to load deliveries."));
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function failDelivery(assignmentId: string) {
    const reason = reasons[assignmentId] || "customer_unreachable";
    setError(null);
    setInfo(null);
    try {
      await apiFetch(`/admin/deliveries/${assignmentId}/fail`, {
        method: "POST",
        body: JSON.stringify({ reason }),
      });
      await load();
      setInfo("Assignment marked failed. The order is back to packed and payment was not captured.");
    } catch (e) {
      setError(unavailableMessage(e, "Could not mark the delivery failed."));
    }
  }

  return (
    <div className="page">
      <PageHeader
        eyebrow="Fleet"
        title="Active deliveries"
        description="Open assignments and rider handoffs across the dark store."
      />
      <StatusBanner error={error} info={info} />

      {loading ? (
        <LoadingBlock />
      ) : items.length === 0 ? (
        <EmptyState
          title="No active deliveries"
          description={info ?? "Nothing in flight right now."}
        />
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Order</th>
                <th>Partner</th>
                <th>Assignment</th>
                <th>Offered</th>
                <th>Estimate</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {items.map((row) => (
                <tr key={row.id}>
                  <td className="mono font-medium">
                    {row.order_number ?? row.order_id.slice(0, 8)}
                  </td>
                  <td>{row.partner_name ?? row.partner_id.slice(0, 8)}</td>
                  <td>
                    <Badge tone={assignmentTone(row.status)}>
                      {formatStatusLabel(row.status)}
                    </Badge>
                  </td>
                  <td className="text-xs text-[var(--muted)]">
                    {row.offered_at ? new Date(row.offered_at).toLocaleString() : "—"}
                  </td>
                  <td className="text-xs text-[var(--muted)]">
                    {row.eta_minutes != null ? `${row.eta_minutes} min estimate` : "—"}
                    {row.route_sequence != null ? ` · stop ${row.route_sequence}` : ""}
                    {row.failure_reason ? ` · ${row.failure_reason}` : ""}
                  </td>
                  <td className="text-right">
                    <div className="flex flex-wrap items-center justify-end gap-2">
                      {row.status === "offered" || row.status === "accepted" || row.status === "in_progress" ? (
                        <>
                          <select
                            className="input w-44"
                            value={reasons[row.id] ?? "customer_unreachable"}
                            onChange={(e) => setReasons((current) => ({ ...current, [row.id]: e.target.value }))}
                          >
                            <option value="customer_unreachable">Customer unreachable</option>
                            <option value="partner_unavailable">Partner unavailable</option>
                            <option value="damaged">Damaged</option>
                          </select>
                          <button type="button" className="btn-ops" onClick={() => void failDelivery(row.id)}>
                            Mark failed
                          </button>
                        </>
                      ) : null}
                      <Link href={`/orders/${row.order_id}`} className="btn-ghost py-1 text-xs">
                        Order
                      </Link>
                    </div>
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