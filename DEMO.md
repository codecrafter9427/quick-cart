# QuickCart — Demo checklist (M1–M5)

## Prerequisites

- [ ] `docker compose up -d` — Postgres healthy on port **5438**
- [ ] `alembic upgrade head` in `backend/`
- [ ] `python seed.py` in `backend/`
- [ ] API running: `uvicorn app.main:app --port 8006`
- [ ] Admin web: `cd web && npm run dev` → http://localhost:3006
- [ ] Optional: Android Studio — `mobile-customer` and/or `mobile-delivery`

## Health & readiness

| Step | Request | Expected |
|------|---------|----------|
| Liveness | `GET /health` | `200`, `service: quickcart` |
| Readiness | `GET /ready` | `200`, `database: ok` |

## Auth (demo)

| Step | Request | Expected |
|------|---------|----------|
| Admin login | `POST /api/v1/auth/demo-login` `{ "email": "admin@demo.quickcart.local", "password": "demo-password" }` | `200`, JWT, `role: admin` |
| Customer login | Same with `customer@demo.quickcart.local` | `role: customer` |
| Partner login | `rider@demo.quickcart.local` | `role: delivery_partner` |
| Bad password | Wrong password | `401`, `error.code: invalid_credentials` |
| Current user | `GET /api/v1/me` + `Authorization: Bearer <token>` | Profile JSON |
| Register (demo) | `POST /api/v1/auth/register` | `201`, new customer + token |
| OTP request | `POST /api/v1/auth/otp/request` `{ "phone": "+919876543210" }` | Message + demo OTP hint |
| OTP verify | `POST /api/v1/auth/otp/verify` `{ "phone": "+919876543210", "otp": "123456" }` | JWT for customer |

## Seed verification (DB / future APIs)

After `python seed.py`:

- [ ] Store **QuickCart Koramangala** (`QC-KOR`)
- [ ] 8 categories, 50+ products, inventory rows (some low stock)
- [ ] Coupons `WELCOME50`, `SAVE20`
- [ ] Sample orders: placed, confirmed, out_for_delivery, delivered, cancelled
- [ ] Customer cart with items
- [ ] Audit log entry `seed.completed`

Re-running seed skips if `admin@demo.quickcart.local` already exists.

## M2 shopping flow (customer token)

| Step | Request | Expected |
|------|---------|----------|
| Home | `GET /api/v1/home` | Store, categories, trending |
| Products | `GET /api/v1/products?sort=price_asc` | Paginated catalog |
| Cart | `GET /api/v1/cart` | Live prices, delivery/tax estimates |
| Add item | `PUT /api/v1/cart/items` `{ "product_id", "quantity" }` | Updated totals |
| Coupon preview | `GET /api/v1/cart?coupon=WELCOME50` | Discount when subtotal ≥ ₹299 |
| Place order | `POST /api/v1/orders` + header `Idempotency-Key: <uuid>` | `201`, stock decremented, cart cleared |
| Idempotent replay | Same `Idempotency-Key` | Same `order.id` |
| Cancel | `POST /api/v1/orders/{id}/cancel` (placed/confirmed) | Inventory restored |
| Admin inventory | `GET /api/v1/admin/inventory` (admin token) | Stock rows |

Checkout body example:

```json
{
  "address_id": "<uuid from GET /addresses>",
  "payment_method": "simulated_online",
  "coupon_code": "WELCOME50"
}
```

Scripts: `backend/scripts/smoke_m2_order.py`, `backend/scripts/smoke_m3_delivery.py` (require running API).

## M3 delivery flow

| Step | Request | Expected |
|------|---------|----------|
| List riders | `GET /api/v1/admin/delivery-partners` (admin) | Partners with `active_assignments` |
| Advance order | `POST /api/v1/admin/orders/{id}/status` `{ "status": "picking" }` then `packed` | FSM-valid transitions only |
| Assign | `POST /api/v1/admin/orders/{id}/assign` `{ "partner_id": "<uuid>" }` | Order `assigned`, assignment `offered` |
| Partner accept | `POST /api/v1/delivery/assignments/{id}/accept` (rider token) | `accepted` |
| Pickup / OFD / deliver | `POST .../status` `{ "status": "picked_up" \| "out_for_delivery" \| "delivered" }` | Simulated tracking events; COD captured on deliver |
| Customer track | `GET /api/v1/orders/{id}/tracking` | `is_simulated: true`, event list |
| Reject offer | `POST /api/v1/delivery/assignments/{id}/reject` | Assignment removed, order `packed` |

**Cancel rules:** `placed`, `confirmed`, `picking`, or `packed` without an active assignment. Use `POST /api/v1/admin/orders/{id}/cancel` or customer cancel on early statuses.

**Seed:** includes a `packed` order (no assignment). Re-run `python seed.py` — if admin already exists, `ensure_m3_demo_order` still adds a packed order when missing.

**Earnings demo:** ₹30 flat per completed delivery — see `GET /api/v1/delivery/earnings`.

## M4 AI (any auth token unless noted)

| Step | Request | Expected |
|------|---------|----------|
| Recommendations | `POST /api/v1/ai/recommendations` `{}` | `200`, `result.products` from seed, `requires_confirmation: false` |
| Shopping help | `POST /api/v1/ai/shopping-assistant` `{ "message": "What is delivery ETA?" }` | `200`, `result.answer` mentions minutes |
| NL search | `POST /api/v1/ai/nl-search` `{ "query": "milk" }` | `200`, `result.filters` and/or `product_ids` |
| Meal ideas | `POST /api/v1/ai/meal-suggestions` `{ "meal_or_cuisine": "breakfast" }` | `200`, grocery `products` list |
| Demand (admin) | `POST /api/v1/ai/demand-insights` | `200`, demand stats in `result` |
| Replenishment draft (admin) | `POST /api/v1/ai/replenishment-draft` | `200`, `requires_confirmation: true`, no stock change |

Optional: set `AI_PROVIDER=ollama` with local Ollama — explanations may use the model; structured facts stay deterministic with demo fallback.

Admin web: http://localhost:3006/ai — Run insight panels against live API.

## M5 polished end-to-end script (~8 minutes)

| # | Action | Show |
|---|--------|------|
| 1 | `GET /health` + `/api/v1/meta` | Version `0.5.0-m5`, milestone `m5` |
| 2 | Admin login on web | Brand-first QuickCart login |
| 3 | Overview → Orders | KPIs + order board |
| 4 | Customer app (or API) place order | Simulated online pay + Idempotency-Key |
| 5 | Admin: confirmed → picking → packed → Assign rider | FSM + partners page |
| 6 | Delivery app: accept → pickup → OFD → deliver | “Demo location — simulated” |
| 7 | Customer order tracking | Simulated timeline |
| 8 | Admin AI → Replenishment draft | `requires_confirmation: true`, no stock change |

## CI

GitHub Actions (`.github/workflows/ci.yml`): backend migrate/seed/pytest + web lint/typecheck.

## M6 pilot (optional, not the local demo)

Local demo stays `DEMO_MODE=true`. A pilot copy should follow [DEPLOY.md](DEPLOY.md): strong `JWT_SECRET`, `DEMO_MODE=false`, backup before migrate ([BACKUP.md](BACKUP.md)). Do not describe simulated pay, OTP, or GPS as live services.