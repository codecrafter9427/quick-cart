"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Badge, orderStatusTone } from "@/components/Badge";
import { LoadingBlock } from "@/components/LoadingBlock";
import { PageHeader } from "@/components/PageHeader";
import { StatusBanner } from "@/components/StatusBanner";
import {
  apiFetch,
  isEndpointUnavailable,
  OrderDetail,
  orderTotal,
  unavailableMessage,
} from "@/lib/api";

export default function OrderDetailPage() {
  const params = useParams();
  const id = String(params.id ?? "");
  const [order, setOrder] = useState<OrderDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    void (async () => {
      setLoading(true);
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
      } finally {
        setLoading(false);
      }
    })();
  }, [id]);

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
      <StatusBanner error={error} />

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
                order.created_at
                  ? new Date(order.created_at).toLocaleString()
                  : "—"
              }
            />
            <Meta label="Payment" value={order.payment_status ?? "—"} />
            <Meta label="Customer" value={order.customer_name ?? "—"} className="sm:col-span-2" />
            <Meta label="Address" value={order.delivery_address ?? "—"} className="sm:col-span-2" />
          </div>

          {order.lines && order.lines.length > 0 ? (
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
                  {order.lines.map((line, idx) => (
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