"use client";

import { useCallback, useEffect, useState } from "react";
import { LoadingBlock } from "@/components/LoadingBlock";
import { PageHeader } from "@/components/PageHeader";
import { StatusBanner } from "@/components/StatusBanner";
import { apiFetch, OrderDetail, unavailableMessage } from "@/lib/api";

type PickMetrics = {
  packed_sessions: number;
  lines_short: number;
  average_duration_seconds: number | null;
};

export default function PickPage() {
  const [orders, setOrders] = useState<OrderDetail[]>([]);
  const [metrics, setMetrics] = useState<PickMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [barcodes, setBarcodes] = useState<Record<string, string>>({});
  const [replacements, setReplacements] = useState<Record<string, string>>({});

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [queue, stats] = await Promise.all([
        apiFetch<OrderDetail[]>("/picker/orders"),
        apiFetch<PickMetrics>("/picker/metrics"),
      ]);
      setOrders(queue);
      setMetrics(stats);
    } catch (err) {
      setError(unavailableMessage(err, "Could not load the picking queue."));
      setOrders([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function run(path: string, success: string) {
    setError(null);
    setInfo(null);
    try {
      await apiFetch(path, { method: "POST", body: "{}" });
      setInfo(success);
      await load();
    } catch (err) {
      setError(unavailableMessage(err, "Pick action failed."));
    }
  }

  async function mark(orderId: string, itemId: string, action: "picked" | "missing") {
    setError(null);
    setInfo(null);
    try {
      await apiFetch(`/picker/orders/${orderId}/lines/${itemId}`, {
        method: "POST",
        body: JSON.stringify({ action }),
      });
      setInfo(action === "picked" ? "Line picked." : "Line marked missing.");
      await load();
    } catch (err) {
      setError(unavailableMessage(err, "Could not update the line."));
    }
  }

  async function scan(orderId: string) {
    const barcode = (barcodes[orderId] ?? "").trim();
    if (!barcode) return;
    setError(null);
    setInfo(null);
    try {
      await apiFetch(`/picker/orders/${orderId}/scan`, {
        method: "POST",
        body: JSON.stringify({ barcode }),
      });
      setInfo("Barcode matched a line.");
      setBarcodes((current) => ({ ...current, [orderId]: "" }));
      await load();
    } catch (err) {
      setError(unavailableMessage(err, "Barcode did not match."));
    }
  }

  async function substitute(orderId: string, itemId: string) {
    const substitutedProductId = (replacements[itemId] ?? "").trim();
    if (!substitutedProductId) return;
    setError(null);
    setInfo(null);
    try {
      await apiFetch(`/picker/orders/${orderId}/lines/${itemId}`, {
        method: "POST",
        body: JSON.stringify({ action: "substituted", substituted_product_id: substitutedProductId }),
      });
      setInfo("Substitution requested. Pack waits for the customer.");
      await load();
    } catch (err) {
      setError(unavailableMessage(err, "Could not request a substitution."));
    }
  }

  return (
    <div className="page">
      <PageHeader
        eyebrow="Fulfillment"
        title="Picking"
        description="Confirmed orders for your stores. Pack only after every line is picked or missing."
      />
      <StatusBanner error={error} info={info} />
      {metrics ? (
        <p className="text-sm text-[var(--muted)]">
          Packed sessions {metrics.packed_sessions} · short lines {metrics.lines_short}
          {metrics.average_duration_seconds != null
            ? ` · average ${Math.round(metrics.average_duration_seconds)}s`
            : ""}
        </p>
      ) : null}
      {loading ? <LoadingBlock label="Loading queue" /> : null}
      {!loading && orders.length === 0 ? <p>No orders are waiting to be picked.</p> : null}
      <div className="grid gap-4">
        {orders.map((order) => (
          <section key={order.id} className="panel p-4">
            <h2 className="text-lg font-semibold">
              {order.order_number ?? order.id.slice(0, 8)} · {order.status}
            </h2>
            <p className="text-sm text-[var(--muted)]">{order.customer_name ?? "Customer"}</p>
            <ul className="mt-3 space-y-2 text-sm">
              {(order.items ?? []).map((line) => (
                <li key={line.id ?? line.product_id} className="flex flex-wrap items-center gap-2">
                  <span>
                    {line.product_name} × {line.quantity} · {line.status ?? "pending"}
                  </span>
                  {order.status === "picking" && line.id ? (
                    <>
                      <button type="button" className="btn-ops" onClick={() => void mark(order.id, line.id!, "picked")}>
                        Picked
                      </button>
                      <button type="button" className="btn-ops" onClick={() => void mark(order.id, line.id!, "missing")}>
                        Missing
                      </button>
                      <input
                        className="input w-48"
                        placeholder="Replacement product id"
                        value={replacements[line.id] ?? ""}
                        onChange={(e) =>
                          setReplacements((current) => ({ ...current, [line.id!]: e.target.value }))
                        }
                      />
                      <button type="button" className="btn-ops" onClick={() => void substitute(order.id, line.id!)}>
                        Substitute
                      </button>
                    </>
                  ) : null}
                </li>
              ))}
            </ul>
            {order.status === "picking" ? (
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <input
                  className="input w-48"
                  placeholder="Barcode"
                  value={barcodes[order.id] ?? ""}
                  onChange={(e) => setBarcodes((current) => ({ ...current, [order.id]: e.target.value }))}
                />
                <button type="button" className="btn-ops" onClick={() => void scan(order.id)}>
                  Match barcode
                </button>
              </div>
            ) : null}
            <div className="mt-3">
              {order.status === "confirmed" ? (
                <button type="button" className="btn-ops" onClick={() => void run(`/picker/orders/${order.id}/start`, "Picking started.")}>
                  Start picking
                </button>
              ) : null}
              {order.status === "picking" ? (
                <button type="button" className="btn-ops" onClick={() => void run(`/picker/orders/${order.id}/pack`, "Order packed.")}>
                  Pack
                </button>
              ) : null}
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}
