"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { EmptyState } from "@/components/EmptyState";
import { LoadingBlock } from "@/components/LoadingBlock";
import { PageHeader } from "@/components/PageHeader";
import { StatusBanner } from "@/components/StatusBanner";
import {
  apiFetch,
  apiFetchList,
  ApiRequestError,
  Category,
  isEndpointUnavailable,
  Product,
  unavailableMessage,
} from "@/lib/api";

export default function ProductsPage() {
  const [items, setItems] = useState<Product[]>([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [showForm, setShowForm] = useState(false);
  const [createAvailable, setCreateAvailable] = useState(true);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    name: "",
    sku: "",
    selling_price: "0",
    category_id: "",
  });

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    setInfo(null);
    try {
      const qs = new URLSearchParams({ page: "1", page_size: "50" });
      if (query.trim()) qs.set("q", query.trim());
      const page = await apiFetchList<Product>(`/products?${qs}`);
      setItems(page.items);
      setTotal(page.total);
    } catch (e) {
      if (isEndpointUnavailable(e)) {
        setInfo("GET /products is not available yet. The catalog table will appear when M2 ships.");
        setItems([]);
        setTotal(0);
      } else {
        setError(unavailableMessage(e, "Failed to load products."));
      }
    } finally {
      setLoading(false);
    }
  }, [query]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    void (async () => {
      try {
        const cats = await apiFetch<Category[] | { items: Category[] }>("/categories");
        const list = Array.isArray(cats) ? cats : (cats.items ?? []);
        setCategories(list);
      } catch {
        /* optional */
      }
    })();
  }, []);

  function onSearch(e: FormEvent) {
    e.preventDefault();
    setQuery(search);
  }

  async function onCreate(e: FormEvent) {
    e.preventDefault();
    if (!createAvailable) return;
    setSaving(true);
    setError(null);
    try {
      await apiFetch<Product>("/admin/products", {
        method: "POST",
        body: JSON.stringify({
          name: form.name.trim(),
          sku: form.sku.trim() || undefined,
          selling_price: form.selling_price,
          category_id: form.category_id || undefined,
        }),
      });
      setForm({ name: "", sku: "", selling_price: "0", category_id: "" });
      setShowForm(false);
      void load();
    } catch (err) {
      if (isEndpointUnavailable(err)) {
        setCreateAvailable(false);
        setInfo("POST /admin/products is not available yet — create form disabled.");
      } else {
        setError(
          err instanceof ApiRequestError ? err.message : "Could not create product.",
        );
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="page">
      <PageHeader
        eyebrow="Catalog"
        title="Products"
        description="Browse and search the dark-store catalog. Admin create uses POST /admin/products when present."
        actions={
          createAvailable ? (
            <button
              type="button"
              className="btn-primary"
              onClick={() => setShowForm((v) => !v)}
            >
              {showForm ? "Hide form" : "New product"}
            </button>
          ) : null
        }
      />
      <StatusBanner error={error} info={info} />

      <form onSubmit={onSearch} className="flex flex-wrap gap-2">
        <input
          className="input max-w-md flex-1"
          placeholder="Search name or SKU…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <button type="submit" className="btn-secondary">
          Search
        </button>
      </form>

      {showForm && createAvailable ? (
        <form onSubmit={onCreate} className="panel grid gap-3 p-4 sm:grid-cols-2">
          <label className="label sm:col-span-2">
            <span>Name</span>
            <input
              className="input"
              required
              value={form.name}
              onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
            />
          </label>
          <label className="label">
            <span>SKU</span>
            <input
              className="input"
              value={form.sku}
              onChange={(e) => setForm((f) => ({ ...f, sku: e.target.value }))}
            />
          </label>
          <label className="label">
            <span>Selling price</span>
            <input
              className="input"
              type="number"
              min="0"
              step="0.01"
              value={form.selling_price}
              onChange={(e) => setForm((f) => ({ ...f, selling_price: e.target.value }))}
            />
          </label>
          <label className="label sm:col-span-2">
            <span>Category</span>
            <select
              className="input"
              value={form.category_id}
              onChange={(e) => setForm((f) => ({ ...f, category_id: e.target.value }))}
            >
              <option value="">—</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </label>
          <div className="sm:col-span-2">
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? "Saving…" : "Create product"}
            </button>
          </div>
        </form>
      ) : null}

      {loading ? (
        <LoadingBlock />
      ) : items.length === 0 ? (
        <EmptyState
          title="No products to show"
          description={
            info ??
            "Try a different search or confirm the API is seeded with catalog data."
          }
        />
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>SKU</th>
                <th>Category</th>
                <th className="text-right">Price</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {items.map((p) => (
                <tr key={p.id}>
                  <td className="font-medium">{p.name}</td>
                  <td className="mono text-[var(--muted)]">{p.sku ?? "—"}</td>
                  <td>{p.category_name ?? "—"}</td>
                  <td className="mono text-right">
                    {p.selling_price ?? p.mrp ?? "—"}
                  </td>
                  <td className="text-right">
                    <Link href={`/products/${p.id}`} className="btn-ghost py-1 text-xs">
                      View
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="border-t border-[var(--border)] px-3 py-2 text-xs text-[var(--muted)]">
            {total} product{total === 1 ? "" : "s"}
          </p>
        </div>
      )}
    </div>
  );
}