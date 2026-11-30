# QuickCart technical architecture

Audit updated for QuickCart 1.1 (`1.1.0`). The M6 description still applies except where this note says otherwise. Verification: `QUICKCART_1_1_VERIFICATION.md`.

1.1 additions: `coupon_redemptions`, `stores.service_postal_codes`, delivery assignments are no longer unique per order (rejected rows are kept), availability for sale is `quantity_on_hand` ( `reserved_quantity` is not a hold), Alembic revision `002_m11_reliability`.

## 1. Overall system

```
Customer Android (Compose)  ─┐
Delivery Android (Compose)  ─┼─► FastAPI /api/v1 ─► PostgreSQL 16 (Docker host :5438)
Admin browser (Next.js :3006)┘         │
                                       ├─ DemoAIProvider (default)
                                       └─ optional Ollama (explanation text only)
```

| Process | Path | Local port |
|---------|------|------------|
| API | `backend/` | 8006 |
| Postgres | `docker-compose.yml` service `db` | 5438 |
| Admin | `web/` | 3006 |
| Customer app | `mobile-customer/` | device/emulator; API `http://10.0.2.2:8006/api/v1` |
| Delivery app | `mobile-delivery/` | same API base |

One database, one seeded store (`stores.code = QC-KOR`). No message bus, no object storage, no payment or maps vendor SDK on the server.

## 2. Android app architecture

Both apps are single-module Gradle projects (`:app`). They do **not** use Hilt, Retrofit, OkHttp, Room, or WorkManager.

Pattern in each app:

- `data/ApiClient.kt` — `HttpURLConnection`, `org.json`, Bearer token
- `data/TokenStore.kt` — SharedPreferences
- `viewmodel/*` — `ViewModel` + manual `ViewModelProvider.Factory`
- `ui/*` — Jetpack Compose, Material 3, Navigation Compose
- `domain/*` — small pure functions with JVM unit tests (not executed in the M6 audit)

Customer navigation (`CustomerApp.kt`): Login outside the shell; bottom nav Home, Search, Cart, Orders, Profile; extra routes category, product, checkout, order detail.

Delivery navigation: Login, then home/availability, assignments, assignment detail, history, profile. Status buttons come from `PartnerStatusActions`. Maps uses an Android `Intent`, not an embedded map.

Auth token is stored on device and sent as `Authorization: Bearer`. There is no refresh flow and no certificate pinning.

## 3. Backend modules and APIs

Package `backend/app`:

| Module | Role |
|--------|------|
| `main.py` | App, CORS, exception handlers, `/health`, `/ready`, `/api/v1/meta` |
| `api/v1/*` | Routers |
| `services/pricing.py`, `cart.py`, `orders.py`, `inventory.py` | Money, cart, checkout, stock |
| `services/order_fsm.py`, `delivery.py` | Status rules and rider flow |
| `services/ai_signals.py`, `ai_customer.py`, `ai_admin.py` | Numbers first, then the AI provider narrates |
| `ai/provider.py`, `demo.py`, `ollama.py` | Provider boundary |
| `security.py` | PBKDF2 passwords, HS256 JWT (`sub`, `role`, `email`) |
| `dependencies.py` | `get_auth_context`, `require_role` |
| `services/audit.py` | Inserts `audit_logs` |
| `seed.py` | Demo data |

Error body: `{ "error": { "code", "message", "details" } }`.

### Route index (prefix `/api/v1` unless noted)

| Area | Methods and paths |
|------|-------------------|
| Health | `GET /health`, `GET /ready`, `GET /api/v1/meta` |
| Auth | `POST /auth/demo-login`, `/auth/register`, `/auth/otp/request`, `/auth/otp/verify` |
| Session | `GET /me` |
| Catalog | `GET /stores`, `/stores/{id}`, `/categories`, `/brands`, `/products`, `/products/{id}`, `/home` |
| Search | `GET /search`, `/search/suggestions`, `/search/popular` |
| Addresses | `GET/POST /addresses`, `PATCH/DELETE /addresses/{id}`, `POST /addresses/{id}/default` |
| Cart | `GET /cart`, `PUT /cart/items`, `DELETE /cart/items/{product_id}`, `DELETE /cart`, `POST /cart/coupon` |
| Coupons | `POST /coupons/validate` |
| Orders | `POST /orders`, `GET /orders`, `GET /orders/{id}`, `POST /orders/{id}/cancel`, `GET /orders/{id}/tracking`, `POST /orders/{id}/reorder` |
| Admin catalog | `POST /admin/products`, `PATCH /admin/products/{id}`, `GET /admin/inventory`, `POST /admin/inventory/adjust` |
| Admin ops | `POST /admin/orders/{id}/status`, `/assign`, `/cancel`, `GET /admin/delivery-partners`, `GET /admin/deliveries` |
| Partner | `GET /delivery/me`, `PATCH /delivery/me/availability`, `GET /delivery/assignments`, `GET /delivery/assignments/{id}`, `POST .../accept`, `POST .../reject`, `POST .../status`, `GET /delivery/history`, `GET /delivery/earnings` |
| AI | `POST /ai/recommendations`, `/shopping-assistant`, `/nl-search`, `/meal-suggestions`, `/demand-insights`, `/sales-summary`, `/low-stock`, `/product-performance`, `/replenishment-draft`, `/delivery-workload`, `/ops-bottlenecks` |

There is no `/reports` router and no `/admin/customers` router.

## 4. Database tables and relationships

UUID primary keys. Money is `Numeric(12,2)`. Timestamps are timezone-aware.

| Table | Relationships that matter |
|-------|---------------------------|
| `users` | Role string. Optional `customer_profiles.user_id` (unique) and `delivery_partners.user_id` (unique). |
| `addresses` | `user_id` → `users`. |
| `categories`, `brands` | Referenced by `products`. |
| `products` | `category_id`, optional `brand_id`. |
| `product_images` | `product_id`. |
| `stores` | One row in seed. |
| `inventories` | Unique (`store_id`, `product_id`). Columns `quantity_on_hand`, `reserved_quantity`, `reorder_level`. |
| `inventory_movements` | Append-only delta rows. `reference_type` / `reference_id` point at an order or `admin_adjust`. |
| `carts` | One per `user_id`. `cart_items` unique (`cart_id`, `product_id`). |
| `coupons` | Standalone. `orders.coupon_id` optional. |
| `orders` | `user_id`, `store_id`, `address_id`, optional `coupon_id`, unique `idempotency_key`. |
| `order_items` | Snapshot `product_name`, `unit_price`, `line_total`. |
| `payments` | Unique `order_id`. |
| `delivery_assignments` | Unique `order_id`, `partner_id` → `delivery_partners`. |
| `delivery_tracking_events` | `assignment_id`. |
| `notifications` | `user_id`. Written by seed only. |
| `audit_logs` | `actor_user_id` nullable, JSON `details`. |
| `idempotency_records` | Unique `key`, stored response JSON. |

ER sketch also lives in `docs/er-diagram.md`. The Alembic revision does not list columns; it calls `Base.metadata.create_all()`. Reviewers should treat the SQLAlchemy models as the schema source of truth.

`reserved_quantity` is not a second stock ledger. Checkout availability is `quantity_on_hand - reserved_quantity`, then the order reduces `quantity_on_hand`.

## 5. Authentication and authorization

1. Client sends email and password to `/auth/demo-login` (or registers, or verifies the demo OTP).
2. Server checks PBKDF2 hash and `is_active`.
3. JWT is HS256, signed with `JWT_SECRET`, lifetime `JWT_ACCESS_TOKEN_HOURS` (demo default 24).
4. `get_auth_context` reloads the user and rejects the token if `role` or `email` no longer match.
5. `require_role(...)` gates cart (customer), delivery routes (delivery_partner), and `/admin/*` (admin).
6. Order read/cancel: admin, or the owning customer. Tracking uses the same rule.
7. AI: recommendations and shopping helpers allow any authenticated role; demand/sales/stock/replenishment require admin; workload and bottlenecks allow admin or delivery_partner.

There is no permission table, no organization id, and no token revocation. Logout is client-side only.

`DEMO_MODE=false` blocks startup when `JWT_SECRET` is a known placeholder or shorter than 32 characters. It does not turn on a different login system; non-demo auth routes return 501.

Login and AI calls use an in-process sliding window (`app/services/rate_limit.py`).

## 6. Order lifecycle and inventory

Admin-only prep transitions (`ADMIN_ADVANCE` in `order_fsm.py`):

`placed → confirmed → picking → packed`

Assignment (`delivery.assign_partner`): order must be packable for assignment, partner `is_available`, then order becomes `assigned` and assignment `offered`.

Partner updates:

| Partner status | Order status | Assignment status |
|----------------|--------------|-------------------|
| accept | stays `assigned` | `accepted` |
| reject | back to `packed` | row deleted |
| `picked_up` | `picked_up` | `in_progress` |
| `out_for_delivery` | `out_for_delivery` | `in_progress` |
| `delivered` | `delivered` | `completed` |

Cancel (`orders.cancel_order`) is allowed in `placed`, `confirmed`, `picking`, `packed` only when there is no assignment in `offered`, `accepted`, or `in_progress`. Each `order_items` quantity is added back to `quantity_on_hand` with an `inventory_movements` row.

Order create (`orders.create_order`), inside one transaction:

1. Replay if `orders.idempotency_key` already exists for this user.
2. Address must belong to the user and `is_serviceable`.
3. Rebuild cart prices on the server. Reject empty cart, out-of-stock lines, or subtotal under `MIN_ORDER_AMOUNT`.
4. `SELECT … FOR UPDATE` inventory rows.
5. Insert `orders`, `order_items` (price snapshot), `payments`.
6. Decrement `quantity_on_hand` and insert movements.
7. Clear cart items.
8. Insert `audit_logs` and `idempotency_records`.
9. Commit.

Client prices are not accepted.

## 7. Payment workflow

`payments.method` is `cod` or `simulated_online`. `payments.provider` is always `demo_pay`.

| Method | At `POST /orders` | Later |
|--------|-------------------|--------|
| `simulated_online` | `payments.status=captured`, order `confirmed`, `provider_ref=demo-<id prefix>` | Cancel of a captured payment sets `refunded` |
| `cod` | `payments.status=pending`, order `placed` | Partner `delivered` sets `captured`. Cancel before that sets `failed` |

No PCI data, no webhook, no idempotency with an external charge id. “Refund” is a status label.

## 8. Delivery assignment and tracking

`delivery_assignments` is one row per order while the offer is active. Reject deletes it so the unique `order_id` can be assigned again.

Each partner status call appends `delivery_tracking_events` with optional lat/lng, a note, and `is_simulated=true`. The customer app and admin order page read `GET /orders/{id}/tracking`. Nothing streams positions. The delivery app can open an external maps app with the address coordinates.

Earnings ignore distance and tips: count of completed assignments times 30 INR.

## 9. AI implementation

`get_ai_provider()` returns `DemoAIProvider` unless `AI_PROVIDER=ollama`.

`DemoAIProvider` turns payloads from `ai_signals.py` into `{ result, explanation, sources, requires_confirmation }`. Examples of deterministic inputs: trending products, cart category overlap, low-stock rows, category revenue from `order_items` joined to orders, open assignment counts, keyword → category/product id lists, meal name → seeded SKUs.

`OllamaAIProvider` calls `POST {OLLAMA_BASE_URL}/api/chat` and, on failure or timeout, returns the demo payload unchanged. It is not allowed to run SQL. Replenishment stays `requires_confirmation: true` and no service writes those quantities into `inventories`.

AI routes sit behind `enforce_ai_rate_limit`.

## 10. External dependencies and limitations

| Dependency | Use | Limitation |
|------------|-----|------------|
| PostgreSQL 16 | System of record | Local Docker volume `quickcart_pgdata`. Backup is a documented `pg_dump`, not a job. |
| FastAPI, SQLAlchemy, Alembic, psycopg, python-jose | API | Demo JWT only. |
| Next.js 15, React 19, Tailwind 3 | Admin | No SSR data layer; pages fetch from the browser with the stored JWT. |
| Android SDK 35 / minSdk 26 | Two apps | Not built in the M6 audit (Gradle wrapper TLS failure). |
| picsum.photos | Seed image URLs | Third-party placeholders, not product photography. |
| Ollama | Optional | Off by default. Not a paid API, also not required for tests. |
| Maps | Android intent only | No Google Maps API key in the repo. |

Not integrated: SMS, email, push, card acquirer, tax engine beyond the flat 5% helper, search engine, CDN, APM, feature flags.

Admin “Customers”, “Promotions”, and “Reports” nav items are non-links. Customer AI and several customer account actions exist only as HTTP routes. See `QUICKCART_FEATURE_INVENTORY.md` and `QUICKCART_M6_COMPLETION_REPORT.md`.
