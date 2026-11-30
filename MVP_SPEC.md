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
| AI recommendations | Stubs (`AI_PROVIDER=demo`) |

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
- [ ] Admin Next.js on 3006 — **M2 UI (follow-on)**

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