"use client";

import { useEffect, useState } from "react";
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

  useEffect(() => {
    if (!id) return;
    void (async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await apiFetch<Product>(`/products/${id}`);
        setProduct(data);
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
      <StatusBanner error={error} />
      {loading ? (
        <LoadingBlock />
      ) : product ? (
        <div className="panel grid gap-4 p-5 sm:grid-cols-2">
          <Detail label="SKU" value={product.sku ?? "—"} />
          <Detail label="Category" value={product.category_name ?? "—"} />
          <Detail
            label="Selling price"
            value={String(product.selling_price ?? product.mrp ?? "—")}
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
    </div>
  );
}

function Detail({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div>
      <p className="text-xs font-semibold uppercase tracking-wide text-[var(--muted)]">{label}</p>
      <p className="mt-1 text-sm font-medium text-[var(--ink)]">{value}</p>
    </div>
  );
}