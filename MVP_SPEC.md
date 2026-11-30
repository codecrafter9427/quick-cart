# QuickCart MVP specification

## Purpose

Single-store quick commerce: browse catalog, cart, checkout, pay (COD / simulated online), assign riders, track delivery — portfolio demo without paid third-party APIs.

## Roles

| Role | Description |
|------|-------------|
| **customer** | Shops, manages addresses, places orders |
| **delivery_partner** | Accepts assignments, delivery tracking |
| **admin** | Store catalog, inventory, orders (M2+ UI) |

## Core entities (M1 schema)

Users & profiles, addresses, categories, brands, products & images, dark store, inventory & movements, cart, coupons, orders & items, payments, delivery assignment & tracking, notifications, audit log, idempotency records.

See [docs/er-diagram.md](docs/er-diagram.md).

## API groups

| Group | Status |
|-------|--------|
| Health `/health`, `/ready` | Implemented (M1) |
| Auth demo-login, register, OTP simulate | Implemented (M1) |
| `GET /me` | Implemented (M1) |
| Catalog, search, home | **M2** |
| Addresses CRUD | **M2** |
| Cart, coupons, checkout, orders | **M2** |
| Admin catalog / inventory adjust | **M2** (API only) |
| Delivery partner APIs | **M3** |
| Admin order FSM / assign | **M3** |
| Customer order tracking (simulated) | **M3** |
| AI recommendations & admin insights | **M4** (`AI_PROVIDER=demo` \| optional `ollama`) |

## M1 acceptance criteria

- [x] Docker Postgres on port 5438 with healthcheck
- [x] Alembic revision `001_m1_foundation` creates all tables
- [x] `seed.py` loads Koramangala store, catalog, users, orders, cart
- [x] Demo JWT auth with role claim; login rate limit
- [x] Errors shaped as `{ "error": { "code", "message", "details" } }`
- [x] Pytest smoke tests for health and auth (against seeded DB)
- [x] Cart/order business services — **M2**
- [x] Pricing: min order ₹99, delivery ₹29 (&lt; ₹399 subtotal), tax 5%, coupon rules
- [x] `POST /orders` idempotency + inventory `FOR UPDATE` + audit
- [x] Pytest `tests/test_m2_cart_orders.py`
- [x] Admin Next.js on 3006 — login, catalog, orders, inventory (M2+); AI console (M4); UI polish (M5)

## M3 order lifecycle FSM

Forward path: `placed → confirmed → picking → packed → assigned → picked_up → out_for_delivery → delivered`.

| Rule | Detail |
|------|--------|
| Admin advance | `placed→confirmed`, `confirmed→picking`, `picking→packed` via `POST /admin/orders/{id}/status` |
| Assign | When `packed` or `confirmed`; partner must be `is_available`; order → `assigned`, assignment → `offered` |
| Cancel | Customer or admin while `placed`, `confirmed`, `picking`, or `packed` **without** active assignment (`offered` / `accepted` / `in_progress`) |
| Reject | Deletes assignment row, order returns to `packed` (audited) |
| COD | `pending` → `captured` on partner `delivered` |
| Tracking | Simulated GPS events on partner status updates |

Partner payout (demo only): **₹30** flat per completed delivery (`GET /delivery/earnings`).

- [x] `app/services/order_fsm.py`, `app/services/delivery.py`
- [x] `POST /admin/orders/{id}/status`, `/assign`, `/cancel`; `GET /admin/delivery-partners`, `/deliveries`
- [x] `/delivery/*` partner APIs
- [x] `GET /orders/{id}/tracking`
- [x] Pytest `tests/test_m3_delivery.py`

## M4 AI layer

| Endpoint | Role | Notes |
|----------|------|-------|
| `POST /ai/recommendations` | any auth | Product picks from trending + cart context |
| `POST /ai/shopping-assistant` | any auth | Q&A / ETA help (deterministic signals) |
| `POST /ai/nl-search` | any auth | Maps query → filters / product ids |
| `POST /ai/meal-suggestions` | any auth | Meal/cuisine → grocery list |
| `POST /ai/demand-insights` | admin | Demand snapshot narration |
| `POST /ai/sales-summary` | admin | Category revenue rollup |
| `POST /ai/low-stock` | admin | Low-stock SKU explanations |
| `POST /ai/product-performance` | admin | Sales rank insights |
| `POST /ai/replenishment-draft` | admin | Draft lines only; `requires_confirmation: true` |
| `POST /ai/delivery-workload` | admin, partner | Open assignments / in-flight orders |
| `POST /ai/ops-bottlenecks` | admin, partner | Picking/packing pipeline friction |

- [x] `AIProvider` + `DemoAIProvider` (offline default); optional `OllamaAIProvider` with demo fallback
- [x] Deterministic math in `app/services/ai_signals.py`; AI narrates only
- [x] Standard envelope: `{ result, explanation, sources, requires_confirmation }`
- [x] AI rate limit via `enforce_ai_rate_limit`
- [x] Pytest `tests/test_m4_ai.py`

## M5 quality & polish

- [x] GitHub Actions CI (Postgres migrate/seed/pytest + web lint/typecheck)
- [x] Version `0.5.0-m5`; `GET /api/v1/meta`
- [x] Customer Android app (`mobile-customer`) — home/search/cart/checkout/orders/tracking
- [x] Delivery Android app (`mobile-delivery`) — partner ops
- [x] Admin brand-first login + dashboard/table polish
- [x] `SECURITY.md` portfolio notes
- [x] Pytest `tests/test_m5_quality.py`
- [x] Expanded `DEMO.md` end-to-end script

## M6 pilot readiness (not GA)

- [x] `DEPLOY.md` — demo vs pilot, migrate, start, honest simulated-system labels
- [x] `BACKUP.md` — dump and restore for Postgres on port 5438
- [x] `DATA_OPS.md` — export, deactivation, retention draft (not legal advice)
- [x] `DEMO_MODE=false` refuses placeholder or short `JWT_SECRET`
- [x] Pytest `tests/test_m6_pilot.py`
- [x] Version `0.6.0-m6`