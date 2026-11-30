# QuickCart M6 completion report

Audit date: 30 November 2026.  
Code reviewed: local `master` at `9455753` (`0.6.0-m6`).  
This report describes what is in the repository. Passing tests and a web build do **not** mean the product is production-ready.

No new product features were added for this audit.

## 1. Features completed in M1–M6

### M1 — Foundation

- PostgreSQL 16 via Docker Compose on host port **5438** (`quickcart-db`).
- SQLAlchemy models and Alembic revision `001_m1_foundation` (schema created with `Base.metadata.create_all()`).
- Demo JWT auth: `POST /api/v1/auth/demo-login`, `POST /api/v1/auth/register`, simulated OTP `POST /api/v1/auth/otp/request` and `/otp/verify`.
- `GET /api/v1/me`, `GET /health`, `GET /ready`.
- Seed: one store (QuickCart Koramangala), 8 categories, 58 products, inventory, coupons, sample users, sample orders, one customer cart.
- Roles stored on `users.role`: `customer`, `delivery_partner`, `admin`.

### M2 — Shopping

- Catalog and search APIs, home feed, addresses, server-priced cart, coupon preview, transactional order create.
- Rules in code: prices from `products.price`, minimum subtotal ₹99, delivery fee ₹29 below ₹399, tax 5% of (subtotal − discount), `Idempotency-Key`, stock check with `FOR UPDATE`, inventory movements on place and cancel.
- Simulated payment provider `demo_pay`.
- Admin catalog APIs: create/patch product, list inventory, stock adjust.
- Next.js admin: login, overview, products (list, detail, create), orders list/detail, inventory list.

### M3 — Delivery operations

- Order FSM for admin prep: `placed → confirmed → picking → packed`.
- Assign available partner, accept/reject, partner status `picked_up` / `out_for_delivery` / `delivered`.
- Tracking events with `is_simulated=true`.
- COD payment moves to `captured` on deliver. Captured online payments move to `refunded` on allowed cancel.
- Admin pages: partners, deliveries, order status/assign/cancel, tracking timeline.
- Delivery Android app source: login, availability, assignments, accept/reject, status updates, maps intent, history, earnings, profile.

### M4 — AI

- `AIProvider`, offline `DemoAIProvider`, optional `OllamaAIProvider` that narrates and falls back to demo.
- Deterministic signals in `app/services/ai_signals.py`. AI does not write orders or inventory.
- Customer and admin/ops routes under `/api/v1/ai/*`.
- Admin `/ai` page with seven insight tabs. Replenishment responses set `requires_confirmation: true`.

### M5 — Polish

- Customer Android source: login/register, home, search, category, product, cart, checkout, orders, simulated tracking, profile (address list + logout).
- GitHub Actions workflow `.github/workflows/ci.yml` (pytest + web lint/typecheck).
- `GET /api/v1/meta`, `SECURITY.md`, admin login/dashboard CSS polish.
- Domain unit-test sources on both Android apps (not executed in this audit).

### M6 — Pilot notes

- `DEPLOY.md`, `BACKUP.md`, `DATA_OPS.md`.
- Startup refuses a placeholder or short `JWT_SECRET` when `DEMO_MODE=false` (`app/startup_checks.py`).
- Version `0.6.0-m6`.

## 2. Partially implemented or missing

| Area | State |
|------|--------|
| Customer notifications, help, terms, recently viewed | Table `notifications` is seeded only. No API or UI. |
| Address management on customer app | API supports create/update/delete/default. App lists addresses and says read-only. |
| Cancel and reorder | API exists. Customer app does not call them. |
| Search filters | API supports brand, category, price sort. Customer app sends query and optional category only. |
| Customer AI | API exists. No mobile UI. |
| Product edit/delete, category/brand admin | Patch product API exists. No delete. Web has create and read, not edit. |
| Inventory adjust and movement history | `POST /api/v1/admin/inventory/adjust` writes `inventory_movements`. Web inventory page is a read-only table. |
| Coupon administration | Validate/apply only. `coupons.usage_limit` is never checked. |
| Customers, promotions, reports admin | Sidebar labels are disabled (“Coming soon”). No customer-admin or report APIs. Sales numbers exist only inside AI endpoints. |
| Picker, store manager, support | Not roles. Admin clicks picking/packed. |
| Multi-store | One seeded store. No store-admin UI. |
| Real OTP, payments, GPS, SMS, push | Simulated or absent. |
| Hilt, Retrofit, Room, WorkManager | Specified originally. Apps use `HttpURLConnection`, SharedPreferences, manual ViewModel factories. |
| Alembic as explicit DDL | One revision calls `create_all` / `drop_all`. Downgrade drops the whole schema. |

## 3. Build results (this audit)

| Target | Command | Result |
|--------|---------|--------|
| Backend | Not a separate compile step. Import happens inside pytest. | Pytest collected and ran (see below). |
| Admin web | `npm run build` in `web/` (Next.js 15.1.0) | **Exit 0.** 11 routes generated, including `/`, `/login`, `/ai`, `/orders`, `/orders/[id]`, `/products`, `/products/[id]`, `/inventory`, `/deliveries`, `/partners`. |
| Customer Android | `mobile-customer\gradlew.bat :app:testDebugUnitTest --offline` | **Failed before compile.** Gradle wrapper could not download its distribution: `PKIX path building failed` / unable to find a valid certification path. No APK. Unit tests in `app/src/test` were **not executed**. |
| Delivery Android | Not invoked separately | Same wrapper pattern. **No assemble or unit-test result** in this audit. |

GitHub Actions was not queried. The workflow file exists; this report does not claim a green remote run.

## 4. Automated test results (this audit)

Command: `backend\.venv\Scripts\pytest.exe tests/ -q`  
Result: **30 passed, 1 warning**, about 4.0s.

Warning: Starlette deprecation — `httpx` with `starlette.testclient`; suggests `httpx2`.

| File | Tests | What they actually cover |
|------|-------|--------------------------|
| `test_m1_auth.py` | 5 | Health, admin login, bad password, `/me`, register |
| `test_m2_cart_orders.py` | 7 | Server price, min order, coupon preview, stock decrement, idempotency replay, cancel restores stock, insufficient stock |
| `test_m3_delivery.py` | 5 | Invalid FSM, admin advance to packed, unavailable partner, COD deliver captures payment, reject returns order to packed |
| `test_m4_ai.py` | 5 | Recommendations, NL search filters, replenishment `requires_confirmation`, inventory unchanged, AI rate limit |
| `test_m5_quality.py` | 4 | Health/ready/meta, 401 error shape, OpenAPI contains AI and delivery paths, product list under 2s |
| `test_m6_pilot.py` | 4 | `DEMO_MODE=false` JWT secret guard only |

Not covered by automation: web UI, Android UI, address CRUD, coupon usage limits, product patch, inventory adjust, OTP, Ollama, reports, notifications.

Android `CartDisplayTest`, `CustomerRoutesTest`, and `PartnerStatusActionsTest` exist as source and were **not run**.

## 5. Manual testing results

**No manual UI or emulator pass was performed for this audit.**

Not exercised by a person in a browser or on a device:

- Admin login, order board, assign rider, AI tabs
- Customer app browse → cart → checkout
- Delivery app accept → deliver
- Maps handoff

Earlier development used FastAPI `TestClient` scripts for order and delivery flows. Those are automated API checks, not manual test records, and they are not re-run as a signed checklist here.

## 6. Known bugs and limitations

These are gaps visible in source, not a claim that every one was reproduced in a UI session.

- Customer app cannot cancel, reorder, add an address, or open AI.
- Profile screen hard-codes “Saved addresses (read-only in MVP)”.
- Admin order cards look for `customer_name`, `order_number`, and `lines`, while `OrderOut` returns `user_id`, `id`, and `items`. Name and order number stay empty unless the client maps them. Line items work only because the page also reads `items`.
- Web cannot adjust stock even though the API can. Negative adjust is rejected in the service; the UI never calls it.
- `coupons.usage_limit` is stored and ignored.
- `reserved_quantity` reduces “available” but orders decrement `quantity_on_hand` only. There is no reservation hold/release workflow.
- Rejecting a delivery **deletes** the assignment row and sets the order back to `packed`. Status `rejected` is not kept for history.
- Partner earnings are a flat **₹30** per completed delivery in `app/services/delivery.py`, not a fare calculation.
- Product images in seed are `https://picsum.photos/...` URLs, not owned assets.
- Re-running `seed.py` skips when the admin user exists, except `ensure_m3_demo_order` may insert another packed order.
- Catalog and search require a Bearer token. There is no anonymous browse API.
- Single dark store. No warehouse transfer.
- In-memory login and AI rate limits reset when the process restarts and are not shared across workers.

## 7. Security issues and production-readiness gaps

M6 documents a pilot posture. The running demo is still a local portfolio app.

| Issue | Evidence |
|-------|----------|
| Shared demo password | Seed and `.env.example`: `demo-password` for admin, customers, and riders |
| OTP is not a secret | `POST /api/v1/auth/otp/request` returns `demo_otp` (default `123456`) whenever `DEMO_MODE=true` |
| Demo auth is the only auth | Non-demo login/register/OTP return 501. No refresh token, SSO, or MFA |
| Weak secret allowed in demo | `validate_settings_for_runtime` returns immediately when `DEMO_MODE=true` |
| JWT in browser `localStorage` | `web/src/lib/auth.ts` |
| Cleartext API for Android debug | `network_security_config` allows HTTP to `10.0.2.2` |
| No card data, but also no real payment verification | `provider="demo_pay"`. Online pay is marked `captured` inside order create with no provider callback |
| AI cannot mutate stock | Tested. A human can still ignore a draft; there is no approval workflow that applies the draft |
| Audit log is incomplete | Written for order create/cancel, status advance, assignment, product create. Not written for inventory adjust, address changes, or login |
| Coupon and stock integrity holes | Usage limit unused. `reserved_quantity` is not a lock around checkout |
| PII | Addresses, phones, and order history sit in Postgres with demo credentials and no encryption-at-rest story beyond whatever Docker provides |
| Dependency and mobile supply chain | Android Gradle could not even download in this environment. No mobile release signing is configured in the audited apps |
| Ops docs are checklists | `BACKUP.md` / `DEPLOY.md` are not automated jobs. No monitoring, alerting, or backup cron is implemented |

**Do not treat `0.6.0-m6` or a green pytest run as a go-live decision.**
