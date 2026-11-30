"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Badge, orderStatusTone } from "@/components/Badge";
import { LoadingBlock } from "@/components/LoadingBlock";
import { PageHeader } from "@/components/PageHeader";
import { StatusBanner } from "@/components/StatusBanner";
import {
  apiFetch,
  apiFetchList,
  canAssignPartner,
  canCancelOrder,
  DeliveryPartner,
  fetchOrderTracking,
  formatStatusLabel,
  isEndpointUnavailable,
  OrderDetail,
  OrderTracking,
  orderLines,
  orderNextStatuses,
  orderPaymentStatus,
  orderPlacedAt,
  orderTotal,
  postOrderAssign,
  postOrderCancel,
  postOrderStatus,
  TrackingEvent,
  unavailableMessage,
} from "@/lib/api";

export default function OrderDetailPage() {
  const params = useParams();
  const id = String(params.id ?? "");
  const [order, setOrder] = useState<OrderDetail | null>(null);
  const [tracking, setTracking] = useState<OrderTracking | null>(null);
  const [partners, setPartners] = useState<DeliveryPartner[]>([]);
  const [partnerId, setPartnerId] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [opsInfo, setOpsInfo] = useState<string | null>(null);
  const [opsError, setOpsError] = useState<string | null>(null);
  const [busyStatus, setBusyStatus] = useState<string | null>(null);
  const [assigning, setAssigning] = useState(false);
  const [trackingNote, setTrackingNote] = useState<string | null>(null);

  const loadOrder = useCallback(async () => {
    if (!id) return;
    setError(null);
    try {
      const data = await apiFetch<OrderDetail>(`/orders/${id}`);
      setOrder(data);
    } catch (e) {
      if (isEndpointUnavailable(e)) {
        setError("GET /orders/{id} is not available yet.");
      } else {
        setError(unavailableMessage(e, "Failed to load order."));
      }
      setOrder(null);
    }
  }, [id]);

  const loadTracking = useCallback(async () => {
    if (!id) return;
    setTrackingNote(null);
    try {
      const data = await fetchOrderTracking(id);
      setTracking(data);
    } catch (e) {
      if (isEndpointUnavailable(e)) {
        setTrackingNote("GET /orders/{id}/tracking is not available yet.");
        setTracking(null);
      } else {
        setTrackingNote(unavailableMessage(e, "Could not load tracking."));
        setTracking(null);
      }
    }
  }, [id]);

  const loadPartners = useCallback(async () => {
    try {
      const page = await apiFetchList<DeliveryPartner>("/admin/delivery-partners");
      setPartners(page.items.filter((p) => p.is_available !== false));
    } catch (e) {
      if (isEndpointUnavailable(e)) {
        setOpsInfo("Partner list API not ready — assignment will activate with M3 backend.");
      }
    }
  }, []);

  const refreshAll = useCallback(async () => {
    setLoading(true);
    await Promise.all([loadOrder(), loadTracking(), loadPartners()]);
    setLoading(false);
  }, [loadOrder, loadTracking, loadPartners]);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  async function advanceStatus(next: string) {
    if (!order) return;
    setOpsError(null);
    setOpsInfo(null);
    setBusyStatus(next);
    try {
      const updated = await postOrderStatus(order.id, next);
      setOrder(updated);
      setOpsInfo(`Status updated to ${formatStatusLabel(next)}.`);
      await loadTracking();
    } catch (e) {
      if (isEndpointUnavailable(e)) {
        setOpsInfo("POST /admin/orders/{id}/status is not available yet.");
      } else {
        setOpsError(unavailableMessage(e, "Could not update status."));
      }
    } finally {
      setBusyStatus(null);
    }
  }

  async function assignPartner() {
    if (!order || !partnerId) return;
    setOpsError(null);
    setOpsInfo(null);
    setAssigning(true);
    try {
      const updated = await postOrderAssign(order.id, partnerId);
      if (updated) setOrder(updated);
      else await loadOrder();
      setOpsInfo("Delivery partner assigned.");
      setPartnerId("");
      await loadTracking();
    } catch (e) {
      if (isEndpointUnavailable(e)) {
        setOpsInfo("POST /admin/orders/{id}/assign is not available yet.");
      } else {
        setOpsError(unavailableMessage(e, "Could not assign partner."));
      }
    } finally {
      setAssigning(false);
    }
  }

  async function autoAssign() {
    if (!order) return;
    setOpsError(null);
    setOpsInfo(null);
    setAssigning(true);
    try {
      await apiFetch(`/admin/orders/${order.id}/auto-assign`, { method: "POST" });
      await loadOrder();
      setOpsInfo("Offered to the available partner with the lightest workload.");
      await loadTracking();
    } catch (e) {
      setOpsError(unavailableMessage(e, "Could not auto-assign a partner."));
    } finally {
      setAssigning(false);
    }
  }

  async function cancelOrder() {
    if (!order) return;
    setOpsError(null);
    setOpsInfo(null);
    setBusyStatus("cancelled");
    try {
      const updated = await postOrderCancel(order.id);
      setOrder(updated);
      setOpsInfo("Order cancelled.");
      await loadTracking();
    } catch (e) {
      if (isEndpointUnavailable(e)) {
        setOpsInfo("POST /admin/orders/{id}/cancel is not available yet.");
      } else {
        setOpsError(unavailableMessage(e, "Could not cancel order."));
      }
    } finally {
      setBusyStatus(null);
    }
  }

  const nextStatuses = order ? orderNextStatuses(order.status) : [];
  const showAssign = order
    ? canAssignPartner(order.status, order.assignment_status)
    : false;
  const showCancel = order ? canCancelOrder(order.status) : false;
  const lines = order ? orderLines(order) : [];
  const events = tracking?.events ?? [];

  return (
    <div className="page">
      <PageHeader
        eyebrow="Fulfillment"
        title={
          order
            ? `Order ${order.order_number ?? order.id.slice(0, 8)}`
            : "Order detail"
        }
        actions={
          <Link href="/orders" className="btn-secondary">
            Back to board
          </Link>
        }
      />
      <StatusBanner error={error ?? opsError} info={opsInfo} />

      {loading ? (
        <LoadingBlock />
      ) : order ? (
        <>
          <div className="panel grid gap-4 p-5 sm:grid-cols-2 lg:grid-cols-4">
            <Meta label="Status">
              <Badge tone={orderStatusTone(order.status)}>{order.status}</Badge>
            </Meta>
            <Meta label="Total" value={`₹${orderTotal(order).toFixed(2)}`} />
            <Meta
              label="Placed"
              value={
                orderPlacedAt(order)
                  ? new Date(orderPlacedAt(order)!).toLocaleString()
                  : "—"
              }
            />
            <Meta label="Payment" value={orderPaymentStatus(order)} />
            <Meta label="Customer" value={order.customer_name ?? "—"} className="sm:col-span-2" />
            <Meta
              label="Instructions"
              value={order.delivery_instructions ?? order.notes ?? "—"}
              className="sm:col-span-2"
            />
          </div>

          {(nextStatuses.length > 0 || showAssign || showCancel) && (
            <section className="panel space-y-4 p-5">
              <h2 className="text-sm font-semibold uppercase tracking-wide text-[var(--muted)]">
                Ops actions
              </h2>
              {nextStatuses.length > 0 || showCancel ? (
                <div className="flex flex-wrap gap-3">
                  {nextStatuses.map((next) => (
                    <button
                      key={next}
                      type="button"
                      className="btn-ops"
                      disabled={busyStatus !== null}
                      onClick={() => void advanceStatus(next)}
                    >
                      {busyStatus === next
                        ? "Updating…"
                        : `Mark ${formatStatusLabel(next)}`}
                    </button>
                  ))}
                  {showCancel ? (
                    <button
                      type="button"
                      className="btn-ops-danger"
                      disabled={busyStatus !== null}
                      onClick={() => void cancelOrder()}
                    >
                      {busyStatus === "cancelled" ? "Cancelling…" : "Cancel order"}
                    </button>
                  ) : null}
                </div>
              ) : (
                <p className="text-sm text-[var(--muted)]">
                  No further prep transitions from this state.
                </p>
              )}

              {showAssign && (
                <div className="flex flex-col gap-3 border-t border-[var(--border)] pt-4 sm:flex-row sm:items-end">
                  <label className="label flex-1 min-w-[12rem]">
                    <span>Assign delivery partner</span>
                    <select
                      className="input"
                      value={partnerId}
                      onChange={(e) => setPartnerId(e.target.value)}
                    >
                      <option value="">Select partner…</option>
                      {partners.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.display_name ?? p.name ?? p.email ?? p.id.slice(0, 8)}
                          {p.vehicle_type ? ` · ${p.vehicle_type}` : ""}
                        </option>
                      ))}
                    </select>
                  </label>
                  <button
                    type="button"
                    className="btn-ops sm:mb-0"
                    disabled={!partnerId || assigning}
                    onClick={() => void assignPartner()}
                  >
                    {assigning ? "Assigning…" : "Assign rider"}
                  </button>
                  <button
                    type="button"
                    className="btn-ops sm:mb-0"
                    disabled={assigning}
                    onClick={() => void autoAssign()}
                  >
                    {assigning ? "Assigning…" : "Auto-assign"}
                  </button>
                </div>
              )}
            </section>
          )}

          <section className="panel p-5">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-[var(--muted)]">
              Delivery tracking
            </h2>
            {trackingNote ? (
              <p className="mt-3 text-sm text-[var(--muted)]">{trackingNote}</p>
            ) : events.length === 0 ? (
              <p className="mt-3 text-sm text-[var(--muted)]">No tracking events yet.</p>
            ) : (
              <ol className="mt-4 space-y-0 border-l-2 border-[var(--accent-soft)] pl-4">
                {events.map((ev, idx) => (
                  <TrackingStep key={ev.id ?? `${ev.status}-${idx}`} event={ev} isLast={idx === events.length - 1} />
                ))}
              </ol>
            )}
          </section>

          {lines.length > 0 ? (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Product</th>
                    <th className="text-right">Qty</th>
                    <th className="text-right">Unit</th>
                    <th className="text-right">Line</th>
                  </tr>
                </thead>
                <tbody>
                  {lines.map((line, idx) => (
                    <tr key={line.id ?? `${line.product_id}-${idx}`}>
                      <td>{line.product_name ?? line.product_id ?? "Item"}</td>
                      <td className="mono text-right">{line.quantity ?? "—"}</td>
                      <td className="mono text-right">{line.unit_price ?? "—"}</td>
                      <td className="mono text-right">{line.line_total ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="text-sm text-[var(--muted)]">No line items in response.</p>
          )}
        </>
      ) : null}
    </div>
  );
}

function TrackingStep({ event, isLast }: { event: TrackingEvent; isLast: boolean }) {
  return (
    <li className={`relative pb-6 ${isLast ? "pb-0" : ""}`}>
      <span
        className="absolute -left-[1.3rem] top-1 h-2.5 w-2.5 rounded-full bg-[var(--accent)] ring-4 ring-[var(--bg-elevated)]"
        aria-hidden
      />
      <p className="text-sm font-semibold text-[var(--ink)]">
        {formatStatusLabel(event.status)}
      </p>
      {event.note ? (
        <p className="mt-0.5 text-sm text-[var(--muted)]">{event.note}</p>
      ) : null}
      <p className="mt-1 text-xs text-[var(--muted)]">
        {event.created_at ? new Date(event.created_at).toLocaleString() : "—"}
        {event.is_simulated ? " · simulated" : ""}
      </p>
    </li>
  );
}

function Meta({
  label,
  value,
  children,
  className,
}: {
  label: string;
  value?: string;
  children?: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={className}>
      <p className="text-xs font-semibold uppercase tracking-wide text-[var(--muted)]">{label}</p>
      <div className="mt-1 text-sm font-medium text-[var(--ink)]">{children ?? value}</div>
    </div>
  );
}