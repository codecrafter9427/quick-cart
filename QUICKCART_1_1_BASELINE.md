# QuickCart 1.1 baseline

Version `1.1.0`. This is the single-store baseline 2.0 may build on. It is not a production launch.

## Frozen behavior

- Roles remain `customer`, `delivery_partner`, and `admin`.
- One active store. Serviceability is that store’s postal-code list or an 8 km radius. Checkout does not trust a client `is_serviceable` flag.
- Prices, tax, delivery fee, coupon discount, and coupon usage limits are calculated on the server.
- Placing an order decrements `quantity_on_hand` under a row lock and writes `inventory_movements`. `reserved_quantity` does not reduce what can be sold.
- `Idempotency-Key` is required. Replaying a key returns the original order.
- Cancel restores stock. A captured payment becomes `refunded`. Any other payment becomes `failed`.
- A rejected delivery assignment stays in the database with status `rejected`. The order returns to `packed` and can be assigned again.
- Partner pay is still a flat ₹30 per completed delivery.
- Tracking coordinates are stored with `is_simulated=true`.
- Payments use `provider=demo_pay`. OTP in demo mode still returns the code in the API response.
- AI remains `DemoAIProvider` by default, with optional local Ollama for explanation text only.

## Still out of scope

Multi-store selection, picker and support roles, wallets, loyalty, promotion admin, report pages, notifications, live GPS, and paid APIs. Those belong to QuickCart 2.0 and are not started.

## Known limits of this baseline

- `gradlew.bat` does not download Gradle on a JVM that rejects the services.gradle.org certificate. Builds recorded in `QUICKCART_1_1_VERIFICATION.md` used the unpacked Gradle 8.9 distribution and Temurin 21 with the Windows trust store.
- Admin inventory adjustment and product save were exercised in the browser. The overview KPI request used `page_size=200`; the API limit was raised to match. Restart the API to pick that up if it was already running.
- Customer and delivery screens compile and their unit tests pass. They were not installed on an emulator in this pass.
- There is still no product delete, no coupon admin UI, and no Customers or Reports module.
