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
  unit_label?: string;
  selling_price?: string | number;
  price?: string | number;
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
  placed_at?: string;
  customer_name?: string | null;
  payment_status?: string | null;
  payment?: { method?: string; status?: string; amount?: string | number } | null;
};

export type OrderLine = {
  id?: string;
  product_id?: string;
  product_name?: string | null;
  quantity?: number | string;
  unit_price?: string | number;
  line_total?: string | number;
  status?: string;
};

export type OrderDetail = OrderSummary & {
  lines?: OrderLine[];
  /** Backend OrderOut field — prefer this; UI also reads `lines`. */
  items?: OrderLine[];
  subtotal?: string | number;
  delivery_fee?: string | number;
  tax_amount?: string | number;
  discount_amount?: string | number;
  notes?: string | null;
  delivery_instructions?: string | null;
  delivery_address?: string | null;
  partner_id?: string | null;
  assignment_status?: string | null;
  placed_at?: string;
  payment?: { method?: string; status?: string; amount?: string | number } | null;
};

export type DeliveryPartner = {
  id: string;
  user_id?: string;
  display_name?: string | null;
  name?: string | null;
  email?: string | null;
  vehicle_type?: string;
  is_available?: boolean;
  rating?: string | number;
  total_deliveries?: number;
  active_assignments?: number;
};

export type DeliveryAssignment = {
  id: string;
  order_id: string;
  order_number?: string | null;
  partner_id: string;
  partner_name?: string | null;
  status: string;
  offered_at?: string;
  accepted_at?: string | null;
  completed_at?: string | null;
  eta_minutes?: number | null;
  route_sequence?: number | null;
  failure_reason?: string | null;
  proof_note?: string | null;
};

export type TrackingEvent = {
  id?: string;
  status: string;
  note?: string | null;
  lat?: string | number | null;
  lng?: string | number | null;
  created_at?: string;
  is_simulated?: boolean;
};

export type OrderTracking = {
  order_id?: string;
  status?: string;
  order_status?: string;
  assignment_id?: string | null;
  is_simulated?: boolean;
  events?: TrackingEvent[];
};

/** Admin prep advances only (POST /admin/orders/{id}/status). Rider leg is partner app. */
const ORDER_STATUS_ADVANCES: Record<string, readonly string[]> = {
  placed: ["confirmed"],
  confirmed: ["picking"],
  picking: ["packed"],
};

const CANCELLABLE_STATUSES = new Set(["placed", "confirmed", "picking", "packed"]);

export function orderNextStatuses(current: string): string[] {
  const key = current.toLowerCase();
  return [...(ORDER_STATUS_ADVANCES[key] ?? [])];
}

export function canCancelOrder(status: string): boolean {
  return CANCELLABLE_STATUSES.has(status.toLowerCase());
}

export function orderLines(order: OrderDetail): OrderLine[] {
  return order.lines ?? order.items ?? [];
}

export function orderPaymentStatus(order: OrderDetail): string {
  return order.payment_status ?? order.payment?.status ?? "—";
}

export function orderPlacedAt(order: OrderDetail): string | undefined {
  return order.placed_at ?? order.created_at;
}

export function canAssignPartner(status: string, assignmentStatus?: string | null): boolean {
  const s = status.toLowerCase();
  if (s === "packed") return true;
  if (s === "assigned" && assignmentStatus?.toLowerCase() === "rejected") return true;
  return false;
}

export function formatStatusLabel(status: string): string {
  return status.replace(/_/g, " ");
}

export async function postOrderStatus(
  orderId: string,
  status: string,
): Promise<OrderDetail> {
  return apiFetch<OrderDetail>(`/admin/orders/${orderId}/status`, {
    method: "POST",
    body: JSON.stringify({ status }),
  });
}

export async function postOrderAssign(
  orderId: string,
  partnerId: string,
): Promise<OrderDetail | undefined> {
  return apiFetch<OrderDetail | undefined>(`/admin/orders/${orderId}/assign`, {
    method: "POST",
    body: JSON.stringify({ partner_id: partnerId }),
  });
}

export async function fetchOrderTracking(orderId: string): Promise<OrderTracking> {
  return apiFetch<OrderTracking>(`/orders/${orderId}/tracking`);
}

export async function postOrderCancel(orderId: string): Promise<OrderDetail> {
  return apiFetch<OrderDetail>(`/admin/orders/${orderId}/cancel`, {
    method: "POST",
  });
}

export type StoreRow = {
  id: string;
  code: string;
  name: string;
  is_open: boolean;
  is_active: boolean;
  capacity_orders: number;
  timezone: string;
  service_postal_codes?: string | null;
};

export type StorePerformance = {
  store_id: string;
  orders_today: number;
  open_orders: number;
  low_stock: number;
  cancellations_today: number;
};

export type InventoryRow = {
  id?: string;
  store_id?: string;
  product_id?: string;
  product_name?: string | null;
  sku?: string | null;
  quantity?: string | number;
  quantity_on_hand?: string | number;
  reserved_quantity?: string | number;
  available?: string | number;
  reorder_threshold?: string | number;
  reorder_level?: string | number;
  is_low_stock?: boolean;
};

export type InventoryMovement = {
  id: string;
  product_id: string;
  product_name?: string;
  quantity_delta: number;
  reason: string;
  created_at: string;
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

/** POST /ai/* insight responses (M4). */
export type AiInsightResponse = {
  result: unknown;
  explanation: string;
  sources: unknown[];
  requires_confirmation: boolean;
};

/** POST /api/v1/ai/{path} — path is e.g. `demand-insights` (no leading slash required). */
export async function postAi(
  path: string,
  body?: unknown,
): Promise<AiInsightResponse> {
  const segment = path.replace(/^\/+/, "").replace(/^ai\//, "");
  return apiFetch<AiInsightResponse>(`/ai/${segment}`, {
    method: "POST",
    body: JSON.stringify(body ?? {}),
  });
}