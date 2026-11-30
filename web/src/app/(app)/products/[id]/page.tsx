"use client";

import { FormEvent, ReactNode, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Badge } from "@/components/Badge";
import { LoadingBlock } from "@/components/LoadingBlock";
import { PageHeader } from "@/components/PageHeader";
import { StatusBanner } from "@/components/StatusBanner";
import {
  apiFetch,
  isEndpointUnavailable,
  Product,
  unavailableMessage,
} from "@/lib/api";

export default function ProductDetailPage() {
  const params = useParams();
  const id = String(params.id ?? "");
  const [product, setProduct] = useState<Product | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [price, setPrice] = useState("");
  const [active, setActive] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!id) return;
    void (async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await apiFetch<Product>(`/products/${id}`);
        setProduct(data);
        setName(data.name);
        setPrice(String(data.price ?? data.selling_price ?? data.mrp ?? ""));
        setActive(data.is_active !== false);
      } catch (e) {
        if (isEndpointUnavailable(e)) {
          setError("Product detail endpoint is not available yet.");
        } else {
          setError(unavailableMessage(e, "Failed to load product."));
        }
      } finally {
        setLoading(false);
      }
    })();
  }, [id]);

  async function save(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await apiFetch(`/admin/products/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ name, price, is_active: active }),
      });
      setInfo("Product updated.");
      setProduct((current) =>
        current ? { ...current, name, price, is_active: active } : current,
      );
      if (active) {
        const data = await apiFetch<Product>(`/products/${id}`);
        setProduct(data);
      }
    } catch (e) {
      setError(unavailableMessage(e, "Could not update product."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="page">
      <PageHeader
        eyebrow="Catalog"
        title={product?.name ?? "Product detail"}
        actions={
          <Link href="/products" className="btn-secondary">
            Back to list
          </Link>
        }
      />
      <StatusBanner error={error} info={info} />
      {loading ? (
        <LoadingBlock />
      ) : product ? (
        <div className="panel grid gap-4 p-5 sm:grid-cols-2">
          <Detail label="SKU" value={product.sku ?? "—"} />
          <Detail label="Category" value={product.category_name ?? "—"} />
          <Detail
            label="Selling price"
            value={String(product.price ?? product.selling_price ?? product.mrp ?? "—")}
          />
          <Detail
            label="Status"
            value={
              product.is_active === false ? (
                <Badge tone="warn">Inactive</Badge>
              ) : (
                <Badge tone="ok">Active</Badge>
              )
            }
          />
          <div className="sm:col-span-2">
            <p className="text-xs font-semibold uppercase tracking-wide text-[var(--muted)]">
              Description
            </p>
            <p className="mt-1 text-sm text-[var(--ink)]">
              {product.description?.trim() || "No description."}
            </p>
          </div>
        </div>
      ) : null}
      {product && (
        <form className="panel grid gap-3 p-5 sm:grid-cols-2" onSubmit={save}>
          <label className="text-sm">
            Name
            <input className="mt-1 w-full rounded border px-2 py-1" value={name} onChange={(e) => setName(e.target.value)} />
          </label>
          <label className="text-sm">
            Price (INR)
            <input className="mt-1 w-full rounded border px-2 py-1" value={price} onChange={(e) => setPrice(e.target.value)} />
          </label>
          <label className="inline-flex items-center gap-2 text-sm">
            <input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} />
            Active
          </label>
          <button className="btn-ops" type="submit" disabled={saving}>
            {saving ? "Saving…" : "Save product"}
          </button>
        </form>
      )}
    </div>
  );
}

function Detail({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div>
      <p className="text-xs font-semibold uppercase tracking-wide text-[var(--muted)]">{label}</p>
      <p className="mt-1 text-sm font-medium text-[var(--ink)]">{value}</p>
    </div>
  );
}