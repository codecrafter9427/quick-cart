import { API_BASE, clearSession, getToken } from "@/lib/auth";

export type ApiError = {
  error: { code: string; message: string; details?: unknown };
};

export class ApiRequestError extends Error {
  status: number;
  code: string;
  details?: unknown;

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function isEndpointUnavailable(err: unknown): boolean {
  return (
    err instanceof ApiRequestError && (err.status === 404 || err.status === 501)
  );
}

export function unavailableMessage(err: unknown, fallback: string): string {
  if (err instanceof ApiRequestError) {
    if (err.status === 404 || err.status === 501) {
      return err.message || fallback;
    }
  }
  return err instanceof Error ? err.message : fallback;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const token = getToken();
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (res.status === 401) {
    clearSession();
    if (typeof window !== "undefined") {
      window.location.href = "/login";
    }
    throw new ApiRequestError(401, "unauthorized", "Session expired");
  }

  if (res.status === 204) {
    return undefined as T;
  }

  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const err = data as ApiError | null;
    throw new ApiRequestError(
      res.status,
      err?.error?.code ?? "http_error",
      err?.error?.message ?? `Request failed (${res.status})`,
      err?.error?.details,
    );
  }
  return data as T;
}

export type Page<T> = {
  items: T[];
  total: number;
  page?: number;
  page_size?: number;
};

/** Normalize list endpoints that may return a page object or a bare array. */
export async function apiFetchList<T>(path: string): Promise<Page<T>> {
  const data = await apiFetch<Page<T> | T[]>(path);
  if (Array.isArray(data)) {
    return { items: data, total: data.length };
  }
  return {
    items: data.items ?? [],
    total: data.total ?? data.items?.length ?? 0,
    page: data.page,
    page_size: data.page_size,
  };
}

export type MeResponse = {
  user_id: string;
  email: string;
  role: string;
  display_name: string;
};

export type Product = {
  id: string;
  sku?: string;
  name: string;
  description?: string | null;
  category_id?: string | null;
  category_name?: string | null;
  selling_price?: string | number;
  mrp?: string | number;
  is_active?: boolean;
  image_url?: string | null;
};

export type Category = {
  id: string;
  name: string;
  slug?: string;
};

export type OrderSummary = {
  id: string;
  order_number?: string;
  status: string;
  total?: string | number;
  grand_total?: string | number;
  created_at?: string;
  customer_name?: string | null;
  payment_status?: string | null;
};

export type OrderLine = {
  id?: string;
  product_id?: string;
  product_name?: string | null;
  quantity?: number | string;
  unit_price?: string | number;
  line_total?: string | number;
};

export type OrderDetail = OrderSummary & {
  lines?: OrderLine[];
  subtotal?: string | number;
  delivery_fee?: string | number;
  notes?: string | null;
  delivery_address?: string | null;
};

export type InventoryRow = {
  id: string;
  product_id?: string;
  product_name?: string | null;
  sku?: string | null;
  quantity?: string | number;
  reserved_quantity?: string | number;
  reorder_threshold?: string | number;
  is_low_stock?: boolean;
};

export function parseMoney(value: string | number | undefined | null): number {
  if (value === undefined || value === null) return 0;
  const n = typeof value === "number" ? value : Number.parseFloat(String(value));
  return Number.isFinite(n) ? n : 0;
}

export function orderTotal(order: OrderSummary | OrderDetail): number {
  return parseMoney(order.grand_total ?? order.total);
}

const DELIVERED_STATUSES = new Set([
  "delivered",
  "completed",
  "captured",
  "paid",
]);

export function isRevenueOrder(status: string): boolean {
  return DELIVERED_STATUSES.has(status.toLowerCase());
}

export function isPendingOrder(status: string): boolean {
  const s = status.toLowerCase();
  return !["delivered", "completed", "cancelled", "refunded"].includes(s);
}