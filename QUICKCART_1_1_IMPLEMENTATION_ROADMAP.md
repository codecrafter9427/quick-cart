# QuickCart 1.1 — Implementation roadmap

Status: **proposal, not started.** Implementation begins only after this roadmap is approved. QuickCart 2.0 does not start until the 1.1 acceptance criteria in this document are met and recorded.

Baseline inspected: repository at `master` after `b46cfe6` (1 December 2026). Prior audit: `QUICKCART_FEATURE_INVENTORY.md`, `QUICKCART_M6_COMPLETION_REPORT.md`, `QUICKCART_TECHNICAL_ARCHITECTURE.md`.

## What 1.1 is

Make the existing single-store customer, admin, and delivery workflows usable end to end, with business rules enforced on the server and results that were actually executed. 1.1 does not add stores, picker or support roles, wallets, loyalty, a promotions admin, a reports module, paid APIs, or live GPS.

Roles stay `customer`, `delivery_partner`, and `admin`.

## Baseline that 1.1 must not pretend is already done

Backend pytest at the M6 audit: **30 passed**. That run did not cover address CRUD, coupon usage limits, inventory adjust, product patch, Android, or the admin UI.

Android evidence from the post-sync check on this machine (not a green wrapper build):

| App | Result |
|-----|--------|
| Delivery | `assembleDebug` and `testDebugUnitTest` succeeded with unpacked Gradle 8.9 and Temurin 21. `PartnerStatusActionsTest`: 3 passed, 0 failed. Debug APK written. |
| Customer | `compileDebugKotlin` failed before the source fix. `b46cfe6` returns the JSON array, makes `navItem` a `RowScope` extension, and imports `Column`. The rebuild after that commit did not finish. **No customer APK and no customer unit-test result exist yet.** |

`gradlew.bat` still fails TLS certificate validation (`PKIX path building failed`) against `services.gradle.org` when the JVM uses its default trust store. Android Studio sync is not the same as a command-line wrapper build. JDK 25 (Android Studio JBR) cannot run Gradle 8.9. Do not mark Android verified until a recorded command produces the APK and test XML.

## Already present and should be preserved

- Server-side prices, tax, delivery fee, and minimum order in `backend/app/services/pricing.py`.
- Order create inside one transaction, `Idempotency-Key`, row lock via `with_for_update`, on-hand decrement, and stock restore on cancel (`orders.py`, `inventory.py`). Tests: `test_idempotency_returns_same_order`, `test_cancel_restores_stock`.
- Coupon active flag, date window, and minimum subtotal in `validate_coupon`. `usage_limit` is stored and not read.
- Cancel sets captured payments to `refunded` and other payments to `failed`. Eligible statuses are `placed`, `confirmed`, `picking`, `packed` with no active assignment.
- Admin prep FSM `placed → confirmed → picking → packed`, then partner `picked_up → out_for_delivery → delivered`.
- Address API: list, create, patch, delete, set default (`backend/app/api/v1/addresses.py`).
- Catalog and search already accept `brand_id` and `sort=price_asc|price_desc|name`.
- Product patch API and inventory adjust API exist. The admin web does not call edit or adjust.
- Reject writes `audit_logs` action `delivery.rejected`, then **deletes** the assignment row (`delivery.py`).

## Work sequence

Do these in order. A later package may start only when the previous package’s tests pass.

### 1.1-A — Android toolchain and an honest build record

Goal: both apps compile from a documented command, and existing unit tests run.

Work:

- Keep Gradle 8.9 and JDK 21. Do not point the build at JDK 25.
- Make `gradlew.bat` resolve the already unpacked Gradle 8.9 distribution without a fresh download, or document a repo-local wrapper property that still verifies the distribution checksum. The Windows trust-store workaround (`javax.net.ssl.trustStoreType=Windows-ROOT`) may be used to fetch dependencies. It is an environment note, not a claim that PKIX is fixed for every JDK.
- Rebuild customer `assembleDebug` and `testDebugUnitTest` after `b46cfe6`.
- Rebuild delivery the same way so both results are from one session.
- Fix only compile and test failures that those commands report.
- Write the commands, exit codes, APK paths, and test names into `QUICKCART_1_1_VERIFICATION.md` when implementation starts. Do not copy the M6 “not executed” lines forward as if they were still current, and do not mark the customer app green until that file has a passing log.

Affected: `mobile-customer`, `mobile-delivery`, wrapper properties, `local.properties` stays gitignored.

Done when: both debug APKs exist from the recorded command, and `CartDisplayTest`, `CustomerRoutesTest`, and `PartnerStatusActionsTest` have pass/fail counts in the verification note.

### 1.1-B — Coupon limits, reservation consistency, and payment/audit gaps

Goal: the rules the schema already implies are enforced, without a new promotions product.

Coupon:

- Add `coupon_redemptions` (coupon, user, order, unique on order). Count redemptions inside the order transaction with a row lock on the coupon.
- Enforce `usage_limit` when it is not null. Null remains unlimited.
- Keep date, active, and minimum-subtotal checks. Reject a second redemption of a limited code past the cap, including two concurrent checkouts.
- Per-customer campaign limits, referral codes, and an admin coupon UI stay in 2.0. 1.1 only stops the existing column from being ignored.

Inventory:

- Checkout already decrements `quantity_on_hand` under `SELECT … FOR UPDATE` and writes `inventory_movements`. That is the stock deduction. `reserved_quantity` is not incremented or released anywhere in services. Seed data sets it to `2` on some rows, which makes `available_quantity` lie.
- 1.1 decision: treat `reserved_quantity` as unused. Availability for sale is `quantity_on_hand` until a real hold exists. Stop subtracting a phantom reserve in `available_quantity` and in the order pre-check. Do not add a second hold that double-counts stock. A reservation ledger is a 2.0 inventory design, after 1.1’s immediate-decrement behavior is tested under concurrency.
- Add a test that two overlapping checkouts cannot sell the last unit twice.

Cancellation and payments:

- Keep stock restoration and the captured → `refunded` / other → `failed` transition.
- Add tests for online cancel (refunded) and COD cancel before delivery (failed, not captured). COD capture on delivered stays as in `test_full_delivery_flow_cod_captured`.
- Cancellation of an order with an assignment stays forbidden. Rejected history must not count as an active assignment (see 1.1-C).

Audit:

- Inventory adjust, coupon redemption, address default change, and product patch write `audit_logs` in the same transaction as the change. Order create, cancel, delivery accept, and delivery reject already write audit rows. Do not add a separate audit microservice.

Idempotency:

- Keep the required `Idempotency-Key` and the conflict when the same key is reused by another user. Add a test that a mismatched replay body does not create a second order.

Affected: `pricing.py`, `orders.py`, `inventory.py`, `admin_catalog.py`, `models/coupon.py`, new redemption model, Alembic revision (replace “only `create_all`” for this change with an explicit upgrade), `tests/`.

Done when: usage past `usage_limit` returns 400, concurrent last-unit checkout allows one order, cancel payment states are tested, and adjust/patch/redemption appear in `audit_logs`.

### 1.1-C — Keep rejected assignments

Goal: rejection is history, not a deleted row.

- Set assignment status to `rejected` instead of `db.delete`.
- Set the order back to `packed` so another partner can be assigned.
- New assignment inserts a new row. Listing “active” assignments excludes `rejected`, `failed`, and `completed`.
- `cancel_order` treats only non-terminal assignments as blocking.
- Update `test_partner_reject_returns_order_to_packed` to assert the row remains with status `rejected`.
- Delivery app copy can say the offer was declined. The history screen should be able to show rejected offers once the API returns them. Do not drop the audit row.

Affected: `backend/app/services/delivery.py`, `orders.py` cancel lookup, delivery list filters, `mobile-delivery` history/detail if they assume the row disappears, `test_m3_delivery.py`.

Done when: reject leaves a `rejected` row, the order is `packed`, a second assignment can be created, and the old test is updated to that behavior.

### 1.1-D — Customer app workflows that already have APIs

Goal: the app calls the APIs it currently only reads.

Addresses (`ProfileScreen` is read-only today; checkout only picks an existing address):

- Create, edit, delete, and set default through the existing address routes.
- Exactly one default. The API already clears the previous default on `POST …/default`.
- Serviceability is computed on the server for the single store. The client must not send `is_serviceable=true` and have it trusted. Use the store’s seeded service postal codes, or haversine distance from `stores.lat/lng` when the address has coordinates. Out-of-area addresses save with `is_serviceable=false` and cannot be selected at checkout. Checkout keeps the existing `address_not_serviceable` error.
- Show that error, plus stock, minimum-order, and coupon errors, on the checkout screen instead of a generic failure.

Orders:

- Cancel from order detail when status is `placed`, `confirmed`, `picking`, or `packed` and no active assignment exists. Hide the action otherwise.
- Reorder calls `POST /orders/{id}/reorder` and opens the cart. Skip inactive products the same way the API already does, and say which lines were skipped if the API returns that detail. If it returns only 204, show a simple “added to cart” and let the cart show what landed.
- Order detail shows status, items, quantities, prices, totals, payment method and status, and the address label. Do not invent an order number column. The id prefix is enough until a 2.0 human order number exists.
- Search sends `brand_id` and `sort` (`name`, `price_asc`, `price_desc`). Brand list comes from `GET /api/v1/brands`.

Session and errors:

- 401 clears the token and returns to login (the client already calls `onSessionExpired` on 401).
- Loading and error text on home, search, cart, checkout, and orders. Network failures stay on the screen with retry.

Out of scope here: notifications, help/legal pages, customer AI UI, recently viewed, wishlists.

Affected: `mobile-customer` `ApiClient.kt`, `ProfileScreen.kt`, `CheckoutScreen.kt`, `OrdersScreen.kt`, `OrderDetailScreen.kt`, `SearchScreen.kt`, new address screens if the profile screen cannot hold the forms cleanly.

Done when: a manual script can create an address, set it default, fail checkout on an unserviceable address, place an order, cancel it, reorder, and filter search by brand and price. Those steps are written in the verification note. Android unit tests cover route names and INR formatting that already exist, plus any new pure functions for “can cancel” and sort query building.

### 1.1-E — Admin essentials already backed by APIs

Goal: product, stock, and order screens show and change the data the API already returns. Do not enable the Customers, Promotions, or Reports nav items.

- Product detail: edit name, price, active flag, brand, and category through `PATCH /api/v1/admin/products/{id}`. No delete route in 1.1.
- Inventory page: adjustment form calling `POST /api/v1/admin/inventory/adjust`, and a movement list from existing `inventory_movements` (add a read endpoint if none exists; do not invent a second ledger).
- Show on-hand, reorder level, and low-stock when on-hand is at or below reorder level. Availability copy matches the 1.1-B rule (on-hand, not phantom reserve).
- Orders list and detail: map `user_id` to a display name. Prefer adding `customer_name` on the admin order serializer from `users` / `customer_profiles` rather than reading fields `OrderOut` does not have (`customer_name`, `order_number`, `lines`). Keep rendering `items`. Show payment status and item quantities.
- Order board keeps the current prep buttons and assign dropdown. Show assignment state, including rejected history, so an operator can assign again after a reject.

Affected: `web/src/app/(app)/products/[id]/page.tsx`, `inventory/page.tsx`, `orders/page.tsx`, `orders/[id]/page.tsx`, `web/src/lib/api.ts`, `backend/app/schemas/order.py` and the order serializer, optional `GET` movements route.

Done when: an admin can create a product, edit its price, adjust stock, see the movement, see the customer name on an order, and pack then assign it. Browser check of those pages is required before 1.1 is called complete. `npm run build` is necessary and not sufficient.

### 1.1-F — Delivery app reliability

The partner API flow is already tested on the server. 1.1 checks the app against that API after 1.1-C.

- Login and availability toggle against the running API.
- Accept, reject, picked up, out for delivery, delivered.
- After 1.1-C, reject leaves history and the order can be offered again.
- Assignment detail shows address, items, and delivery instructions (the payload already has them).
- Failed HTTP and timeouts set an error on the screen. The app does not report success when the call failed.
- History and earnings still use the existing endpoints. Earnings remain flat ₹30. Do not redesign pay in 1.1.
- Tracking coordinates stay `is_simulated=true`. Do not describe them as live GPS.

Affected: `mobile-delivery` view models and `ApiClient.kt`.

Done when: the verification note records a partner session on the demo API: login, available, accept or reject, and a status walk on a packed demo order. `PartnerStatusActionsTest` still passes.

### 1.1-G — Automated tests and the core journey

Add API tests, not UI screenshots, for:

- Address create, patch, delete, single default, and server-side serviceability.
- Coupon math already covered, plus usage limit and concurrent overuse.
- Inventory: last unit sold once; adjust writes a movement and an audit row; cancel restores on-hand.
- Order create idempotency and cancel payment states.
- Reject keeps the row; second assignment succeeds; illegal FSM moves still fail.
- Customer cannot cancel another user’s order; partner cannot accept another partner’s assignment; inventory adjust requires admin.
- Android: existing domain tests plus small pure tests for cancel eligibility and search query parameters. No new emulator framework in 1.1.

End-to-end, executed and written down, not inferred from unit tests:

1. Customer searches, filters by brand or price, adds to cart.
2. Customer checks out with a serviceable default address.
3. Admin sees the customer name, packs the order, assigns the demo partner.
4. Partner accepts, marks picked up, out for delivery, and delivered.
5. Customer sees `delivered`.

A second pass: place, cancel, stock returns, reorder into the cart.

Backend pytest must be re-run after these tests exist. Record the count. Do not reuse “30 passed” as the 1.1 result.

### 1.1-H — Freeze

When A–G are done:

- Update `QUICKCART_FEATURE_INVENTORY.md` and `QUICKCART_TECHNICAL_ARCHITECTURE.md` to match the code.
- Add `QUICKCART_1_1_VERIFICATION.md` with commands and results.
- Add `QUICKCART_1_1_BASELINE.md` listing what 2.0 is allowed to build on and what is still simulated (OTP, demo pay, simulated coordinates, flat ₹30, DemoAIProvider).
- Tag or commit message should say `1.1` only after that note exists.

## Acceptance criteria

- Both Android projects have a recorded successful `assembleDebug` and unit-test run.
- Customer can manage addresses, check out, cancel an eligible order, reorder, and filter search.
- Admin can create and edit a product, adjust stock, see movements, and operate the existing order board with a real customer name.
- Coupon usage limits, stock races, cancel payment states, and rejected-assignment history have passing tests.
- The browse → checkout → pack → deliver path was executed and written down.
- Docs match the code. Known leftovers (no live GPS, no SMS, no payment gateway, no promotions admin) stay listed as out of scope.

## Implementation rule

No 1.1 code until this roadmap is approved. No 2.0 feature work until 1.1-H is written from execution evidence.
