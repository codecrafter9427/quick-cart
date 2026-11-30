# QuickCart 1.1 verification

Recorded 1 December 2026 on this machine. Commands that are not listed here were not run.

## Backend

Working directory: `backend`

```
.\.venv\Scripts\alembic.exe upgrade head
```

Result: upgrade `001_m1_foundation -> 002_m11_reliability` completed.

```
.\.venv\Scripts\pytest.exe tests -q --tb=line
```

Result: **38 passed**, 1 Starlette/httpx deprecation warning, about 6.4s.

Included in that run:

- Existing M1–M6 tests.
- `test_address_serviceability_ignores_client_flag`
- `test_coupon_usage_limit`
- `test_idempotent_replay_does_not_create_second_order`
- `test_cancel_payment_states`
- `test_customer_cannot_cancel_another_customers_order`
- `test_inventory_adjust_requires_admin_and_writes_audit`
- `test_overlapping_checkouts_sell_last_unit_once` (one 201 and one 400)
- `test_partner_reject_returns_order_to_packed` now expects a kept `rejected` row and a second assignment.
- `test_core_journey_search_checkout_deliver`: search, cart, COD checkout, admin prep to packed, assign, accept, picked up, out for delivery, delivered. Customer read shows `delivered` and payment `captured`.

## Admin web

Working directory: `web`

```
npm run build
```

Result: **exit 0**. Next.js 15.1.0 compiled and generated 11 routes, including `/inventory`, `/orders`, `/orders/[id]`, `/products/[id]`.

Browser check on `http://localhost:3006` after demo admin login:

- Inventory loaded 58 products, showed movement history, and saved an Apple Shimla `+1` adjustment with reason `count`, then a `-1` `count_revert`.
- Product detail for Apple Shimla saved the existing name and price and showed “Product updated.”
- Orders list rendered rows (customer name `Asha Kumar` was also returned by `GET /orders`).

The overview page requested `/orders?page_size=200`, which the API rejected at `le=100`. The limit is now 200. That process was not restarted in the browser session, so the overview KPI error was not rechecked after the change.

## Android

JDK: `C:\Users\DinsLav\.jdks\temurin-21.0.7`. Gradle binary: unpacked Gradle 8.9 (not `gradlew.bat`). Daemon JVM arg: `-Djavax.net.ssl.trustStoreType=Windows-ROOT`.

`gradlew.bat` was not re-run. It still fails TLS certificate validation against `services.gradle.org` when the JVM uses its default trust store. The recorded builds call the unpacked Gradle 8.9 `gradle.bat` directly.

Customer (`mobile-customer`):

```
gradle.bat :app:assembleDebug :app:testDebugUnitTest
```

Result: **BUILD SUCCESSFUL in 52s**. APK `mobile-customer/app/build/outputs/apk/debug/app-debug.apk` (16,894,393 bytes).

Unit tests, 0 failures:

- `CartDisplayTest` 4
- `CustomerRoutesTest` 1
- `OrderActionsTest` 2

Delivery (`mobile-delivery`): same command. **BUILD SUCCESSFUL in 5s**. `PartnerStatusActionsTest` 3 passed, 0 failures. APK `mobile-delivery/app/build/outputs/apk/debug/app-debug.apk`.

No emulator session was run. Address forms, cancel, reorder, and search chips are compiled into the customer APK and were not tapped on a device.

## Not claimed

- Live GPS, SMS, or a payment gateway.
- A browser click-through of the new admin forms.
- An emulator walkthrough of the customer or delivery apps.
- `gradlew.bat` succeeding without the Windows trust-store workaround.
