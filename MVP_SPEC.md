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

| Group | M1 status |
|-------|-----------|
| Health `/health`, `/ready` | Implemented |
| Auth demo-login, register, OTP simulate | Implemented |
| `GET /me` | Implemented |
| Catalog, cart, checkout, orders | Schema + seed only |
| Delivery partner APIs | Schema + seed only |
| Admin APIs | M2+ |
| AI recommendations | Stubs (`AI_PROVIDER=demo`) |

## M1 acceptance criteria

- [x] Docker Postgres on port 5438 with healthcheck
- [x] Alembic revision `001_m1_foundation` creates all tables
- [x] `seed.py` loads Koramangala store, catalog, users, orders, cart
- [x] Demo JWT auth with role claim; login rate limit
- [x] Errors shaped as `{ "error": { "code", "message", "details" } }`
- [x] Pytest smoke tests for health and auth (against seeded DB)
- [ ] Cart/order business services — **M2**
- [ ] Admin Next.js on 3006 — **M2**