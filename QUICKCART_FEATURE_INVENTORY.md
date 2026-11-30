# QuickCart feature inventory

Status meanings:

- **Implemented and verified** — behavior is in the code and covered by a pytest that passed in this audit (30 tests, 30 November 2026).
- **Implemented but not verified** — endpoint or screen exists; this audit did not click through it, and no automated test asserts that screen.
- **Partially implemented** — schema, API, or UI exists, but the workflow is incomplete or disconnected.
- **Not implemented** — no role, route, or screen does this.

Web compile was verified (`npm run build`, exit 0). That verifies the admin bundle, not each click path. Android screens were not installed or tested.

Roles in code: `customer`, `delivery_partner`, `admin` (`app/models/enums.py`). No picker, store manager, or support role.

## Customer

| Feature | Status | Where it actually lives |
|---------|--------|-------------------------|
| Registration | Implemented and verified | `POST /api/v1/auth/register` creates `users` + `customer_profiles`. Test: `test_register_creates_customer`. Customer app has a register tab (not UI-tested). |
| Password login | Implemented and verified | `POST /api/v1/auth/demo-login`. Tests for admin success and bad password. Customer app calls the same endpoint. |
| OTP login | Partially implemented | `POST /api/v1/auth/otp/request` returns demo code `123456`. `POST /api/v1/auth/otp/verify` issues a JWT if `users.phone` matches. No SMS. No automated test. No mobile OTP screen found. |
| Profile read | Implemented but not verified | `GET /api/v1/me`. Admin `/me` is tested. Customer profile screen shows the name passed after login plus addresses. |
| Multiple addresses API | Implemented but not verified | `GET/POST /api/v1/addresses`, `PATCH/DELETE /api/v1/addresses/{id}`, `POST .../default`. |
| Address management in the app | Partially implemented | `ProfileScreen.kt` lists addresses and labels them read-only. Checkout only selects an existing address. |
| Serviceability by location | Partially implemented | `addresses.is_serviceable` is checked at order create. No geo fence service. Seed marks demo addresses serviceable. |
| Home: store, ETA, categories, trending, offers | Implemented but not verified | `GET /api/v1/home`. Customer `HomeScreen` calls `getHome()`. ETA is the store’s `delivery_eta_minutes` (seeded 15), not a live calculation. |
| Frequently purchased | Partially implemented | Home payload includes a list built in catalog code from order history when present; otherwise it falls back. Not separately tested. |
| Recently viewed | Not implemented | No table or client store for product views. Search history is a local `SearchHistoryStore` only. |
| Search, suggestions, popular terms | Implemented but not verified | `GET /api/v1/search`, `/search/suggestions`, `/search/popular`. App calls them. |
| Category filter | Partially implemented | API and app category browse exist. |
| Brand filter and price sort | Partially implemented | Query params exist on `GET /api/v1/products` and `/search`. Customer `searchProducts()` does not send `brand_id` or `sort`. |
| Product detail, add to cart | Implemented but not verified | `GET /api/v1/products/{id}`, `PUT /api/v1/cart/items`. |
| Related products | Implemented but not verified | Product detail API returns related items (same category, limited). |
| Cart totals, qty, remove | Implemented and verified (API) | `GET /api/v1/cart`, `PUT/DELETE` items. `test_cart_recalculates_server_price`. App cart screen exists, not UI-tested. |
| Coupon | Partially implemented | `GET /api/v1/cart?coupon=`, `POST /api/v1/cart/coupon`, `POST /api/v1/coupons/validate`. Preview tested (`WELCOME50`). `usage_limit` is not enforced. App has a coupon field. |
| Minimum order, delivery fee, tax | Implemented and verified | `app/services/pricing.py`. `test_min_order_not_met`. Defaults ₹99 / ₹29 / 5%. |
| Checkout address, instructions, payment choice | Implemented but not verified (app) / API verified for place | `POST /api/v1/orders` with `Idempotency-Key`. Methods `cod` and `simulated_online` only. |
| Order confirmation | Implemented and verified (API) | Online payment stores `payments.status=captured` and order `confirmed`. COD stores `pending` and order `placed`. |
| Order history and detail | Implemented but not verified | `GET /api/v1/orders`, `GET /api/v1/orders/{id}`. Customer app lists and opens them. |
| Cancel | Implemented and verified (API) | `POST /api/v1/orders/{id}/cancel` and admin cancel. Allowed for `placed`, `confirmed`, `picking`, `packed` without an active assignment. Stock restored in `test_cancel_restores_stock`. **App does not call cancel.** |
| Reorder | Partially implemented | `POST /api/v1/orders/{id}/reorder` copies lines into the cart (204). No test. No app button. |
| Live tracking | Partially implemented | `GET /api/v1/orders/{id}/tracking` returns events with `is_simulated`. App shows a simulated banner. No GPS SDK. Not in pytest. |
| Notifications | Not implemented | `notifications` row inserted by seed. No router. |
| Help, terms, privacy | Not implemented | No screens or endpoints. |
| Shopping AI, NL search, meal ideas | Partially implemented | `POST /api/v1/ai/recommendations`, `/shopping-assistant`, `/nl-search`, `/meal-suggestions`. Recommendations and NL search are tested. **No customer UI.** |
| Logout | Implemented but not verified | App clears SharedPreferences token. Server has no revoke list; JWT stays valid until expiry. |

## Delivery partner

| Feature | Status | Where it actually lives |
|---------|--------|-------------------------|
| Login | Implemented but not verified | Same demo-login. App prefills `rider@demo.quickcart.local`. No partner-specific pytest login. |
| Availability toggle | Implemented but not verified | `PATCH /api/v1/delivery/me/availability`. Assign rejects unavailable partners (`test_assign_unavailable_partner_fails`). |
| Profile, vehicle, rating | Implemented but not verified | `GET /api/v1/delivery/me`. Rating is a seeded decimal, not computed from reviews. |
| Assigned / offered list | Implemented but not verified | `GET /api/v1/delivery/assignments`. |
| Accept | Implemented but not verified as its own test | `POST /api/v1/delivery/assignments/{id}/accept`. Used inside `test_full_delivery_flow_cod_captured`. |
| Reject | Implemented and verified | `POST .../reject` deletes the assignment and sets the order to `packed`. |
| Pickup, out for delivery, delivered | Implemented and verified (API) | `POST .../status` with `picked_up`, `out_for_delivery`, `delivered`. Writes `delivery_tracking_events`. App sends lat/lng from the client; server stores them and marks `is_simulated`. |
| Customer address and instructions | Implemented but not verified | Assignment detail includes address and `delivery_instructions`. |
| Maps handoff | Implemented but not verified | `MapsIntents.kt` builds a geo/maps intent. No in-app navigation. |
| History | Implemented but not verified | `GET /api/v1/delivery/history`. |
| Earnings | Partially implemented | `GET /api/v1/delivery/earnings`. Flat ₹30 per completed delivery. Not tested. |
| Offline task queue | Not implemented | No Room queue or WorkManager. |
| Ops AI | Partially implemented | `POST /api/v1/ai/delivery-workload` and `/ops-bottlenecks` allow admin or partner. No delivery-app screen. |

## Admin

| Feature | Status | Where it actually lives |
|---------|--------|-------------------------|
| Login and shell | Implemented but not verified | `/login`, `AppShell`. JWT in `localStorage`. |
| Overview KPIs | Partially implemented | `/` loads `/orders` and `/admin/inventory` in the browser and sums client-side. No dedicated dashboard API. Not UI-tested. |
| Product list and detail | Implemented but not verified | Web `/products`, `/products/[id]` via public catalog routes. |
| Product create | Partially implemented | Web form calls `POST /api/v1/admin/products`. No pytest. No image upload; optional URL string. |
| Product edit and delete | Partially implemented | `PATCH /api/v1/admin/products/{id}` exists. No web edit form. No delete route. |
| Categories and brands | Partially implemented | `GET /api/v1/categories`, `GET /api/v1/brands`. No create/update/delete. |
| Inventory levels | Implemented but not verified | `GET /api/v1/admin/inventory`. Web table only. |
| Stock adjustment | Partially implemented | `POST /api/v1/admin/inventory/adjust` updates `inventories` and inserts `inventory_movements`. **No admin button.** No pytest. No `audit_logs` row. |
| Low-stock alerts | Partially implemented | AI `POST /api/v1/ai/low-stock` explains rows at/under reorder level. No alert inbox. |
| Warehouse locations | Partially implemented | One `stores` row. No location hierarchy. |
| Order list and detail | Implemented but not verified | `GET /api/v1/orders` (admin sees all). Web filters by status. Customer name is not on `OrderOut`, so the table cannot show a real name. |
| Status updates (prep) | Implemented and verified | `POST /api/v1/admin/orders/{id}/status` for `placed→confirmed→picking→packed` only. `test_admin_advance_confirmed_to_packed`, `test_fsm_invalid_transition`. Web buttons follow that set. |
| Assign partner | Implemented and verified (rule) | `POST /api/v1/admin/orders/{id}/assign`. Unavailable partner test. Happy-path assign is inside the COD flow test. Web dropdown calls it. |
| Cancel and refund flag | Implemented and verified (cancel) | Admin `POST /api/v1/admin/orders/{id}/cancel`. Refund is a `payments.status` change to `refunded` or `failed`, not money movement. |
| Delivery partners list | Implemented but not verified | `GET /api/v1/admin/delivery-partners`. Web `/partners` is read-only (no create partner, no availability edit). |
| Active assignments | Implemented but not verified | `GET /api/v1/admin/deliveries`. Web `/deliveries`. |
| Delivery performance reports | Partially implemented | AI ops endpoints only. No report page. |
| Customer profiles and account status | Not implemented | Sidebar “Customers” is disabled. No admin user API. `users.is_active` exists but nothing in the admin UI toggles it. |
| Coupons and campaigns | Not implemented in admin UI | Coupons are seed data plus customer validate/apply. Sidebar “Promotions” is disabled. |
| Sales / category / cancellation / inventory reports | Not implemented as reports | Sidebar “Reports” is disabled. Closest substitutes: `POST /api/v1/ai/sales-summary`, `/demand-insights`, `/product-performance`, `/low-stock`. |
| AI console | Partially implemented | Web `/ai` posts to seven endpoints. Replenishment confirmation flag is tested on the API. The page itself was not clicked. Draft is not applied to stock. |

## Other roles

| Role | Status |
|------|--------|
| Picker | **Not implemented.** Admin sets `picking` and `packed`. |
| Store manager | **Not implemented.** Same admin user operates the single store. |
| Support agent | **Not implemented.** No tickets, refunds desk, or impersonation. |
| Anonymous shopper | **Not implemented.** Catalog routes use `get_auth_context`. |

## Simulated or hardcoded behavior (do not describe as live integrations)

- OTP code returned in the API response.
- Payments: `provider=demo_pay`, no gateway.
- Tracking coordinates stored with `is_simulated=true`.
- Partner pay: ₹30 per completed delivery.
- Product photos: picsum URLs from `seed.py`.
- AI: `DemoAIProvider` by default. Ollama only rewrites explanation text when `AI_PROVIDER=ollama` and a local server answers.
- Home banners: static list in the home API, not a campaign table.
