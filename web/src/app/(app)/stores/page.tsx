"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { LoadingBlock } from "@/components/LoadingBlock";
import { PageHeader } from "@/components/PageHeader";
import { StatusBanner } from "@/components/StatusBanner";
import { apiFetch, StorePerformance, StoreRow, unavailableMessage } from "@/lib/api";

export default function StoresPage() {
  const [stores, setStores] = useState<StoreRow[]>([]);
  const [stats, setStats] = useState<Record<string, StorePerformance>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [sourceId, setSourceId] = useState("");
  const [destId, setDestId] = useState("");
  const [productId, setProductId] = useState("");
  const [quantity, setQuantity] = useState("1");
  const [saving, setSaving] = useState(false);
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [address, setAddress] = useState("");
  const [postal, setPostal] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const rows = await apiFetch<StoreRow[]>("/admin/stores");
      setStores(rows);
      const next: Record<string, StorePerformance> = {};
      for (const store of rows) {
        next[store.id] = await apiFetch<StorePerformance>(`/admin/stores/${store.id}/performance`);
      }
      setStats(next);
      if (!sourceId && rows[0]) setSourceId(rows[0].id);
      if (!destId && rows[1]) setDestId(rows[1].id);
    } catch (err) {
      setError(unavailableMessage(err, "Failed to load stores."));
    } finally {
      setLoading(false);
    }
  }, [destId, sourceId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function onCreate(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setInfo(null);
    setError(null);
    try {
      await apiFetch("/admin/stores", {
        method: "POST",
        body: JSON.stringify({
          name,
          code,
          address_text: address,
          lat: 12.97,
          lng: 77.59,
          service_postal_codes: postal,
          capacity_orders: 500,
          is_open: true,
        }),
      });
      setInfo("Store created.");
      setName("");
      setCode("");
      setAddress("");
      setPostal("");
      await load();
    } catch (err) {
      setError(unavailableMessage(err, "Could not create the store."));
    } finally {
      setSaving(false);
    }
  }

  async function toggleOpen(store: StoreRow) {
    setError(null);
    setInfo(null);
    try {
      await apiFetch(`/admin/stores/${store.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_open: !store.is_open }),
      });
      setInfo(store.is_open ? "Store closed." : "Store opened.");
      await load();
    } catch (err) {
      setError(unavailableMessage(err, "Could not update the store."));
    }
  }

  async function onTransfer(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setInfo(null);
    setError(null);
    try {
      await apiFetch("/admin/inventory/transfer", {
        method: "POST",
        body: JSON.stringify({
          source_store_id: sourceId,
          dest_store_id: destId,
          product_id: productId,
          quantity: Number(quantity),
        }),
      });
      setInfo("Transfer saved.");
      await load();
    } catch (err) {
      setError(unavailableMessage(err, "Transfer failed."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="page">
      <PageHeader
        eyebrow="Network"
        title="Stores"
        description="Open stores, today's counts, and stock transfers."
      />
      <StatusBanner error={error} info={info} />
      {loading ? <LoadingBlock label="Loading stores" /> : null}
      {!loading && stores.length === 0 ? <p>No stores in your access.</p> : null}
      <div className="grid gap-4 md:grid-cols-2">
        {stores.map((store) => {
          const perf = stats[store.id];
          return (
            <section key={store.id} className="panel p-4">
              <h2 className="text-lg font-semibold text-stone-900">
                {store.name}{" "}
                <span className="text-sm font-normal text-stone-500">{store.code}</span>
              </h2>
              <p className="mt-1 text-sm text-stone-600">
                {store.is_open ? "Open" : "Closed"} · capacity {store.capacity_orders} · {store.timezone}
              </p>
              <button type="button" className="btn-ops mt-3" onClick={() => void toggleOpen(store)}>
                {store.is_open ? "Close store" : "Open store"}
              </button>
              {perf ? (
                <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
                  <div>Orders today: {perf.orders_today}</div>
                  <div>Open orders: {perf.open_orders}</div>
                  <div>Low stock: {perf.low_stock}</div>
                  <div>Cancellations today: {perf.cancellations_today}</div>
                </dl>
              ) : null}
            </section>
          );
        })}
      </div>
      <form onSubmit={onCreate} className="panel mt-6 grid gap-3 p-4 md:grid-cols-2">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-[var(--muted)] md:col-span-2">
          New store
        </h2>
        <label className="text-sm">
          Name
          <input className="mt-1 w-full rounded border px-2 py-1" value={name} onChange={(e) => setName(e.target.value)} required />
        </label>
        <label className="text-sm">
          Code
          <input className="mt-1 w-full rounded border px-2 py-1" value={code} onChange={(e) => setCode(e.target.value)} required />
        </label>
        <label className="text-sm md:col-span-2">
          Address
          <input className="mt-1 w-full rounded border px-2 py-1" value={address} onChange={(e) => setAddress(e.target.value)} required />
        </label>
        <label className="text-sm">
          Postal codes
          <input className="mt-1 w-full rounded border px-2 py-1" value={postal} onChange={(e) => setPostal(e.target.value)} placeholder="560001" />
        </label>
        <button type="submit" disabled={saving} className="btn-ops self-end">
          Create store
        </button>
      </form>
      <form onSubmit={onTransfer} className="panel mt-6 grid gap-3 p-4 md:grid-cols-2">
        <label className="text-sm">
          Source store
          <select className="mt-1 w-full rounded border px-2 py-1" value={sourceId} onChange={(e) => setSourceId(e.target.value)}>
            {stores.map((store) => (
              <option key={store.id} value={store.id}>
                {store.code}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm">
          Destination store
          <select className="mt-1 w-full rounded border px-2 py-1" value={destId} onChange={(e) => setDestId(e.target.value)}>
            {stores.map((store) => (
              <option key={store.id} value={store.id}>
                {store.code}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm md:col-span-2">
          Product id
          <input className="mt-1 w-full rounded border px-2 py-1" value={productId} onChange={(e) => setProductId(e.target.value)} required />
        </label>
        <label className="text-sm">
          Quantity
          <input className="mt-1 w-full rounded border px-2 py-1" value={quantity} onChange={(e) => setQuantity(e.target.value)} />
        </label>
        <button type="submit" disabled={saving} className="self-end rounded bg-stone-900 px-3 py-2 text-sm text-white">
          {saving ? "Saving…" : "Transfer stock"}
        </button>
      </form>
    </div>
  );
}
