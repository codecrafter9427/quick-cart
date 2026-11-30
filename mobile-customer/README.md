# QuickCart Customer (Android M5)

Kotlin + Jetpack Compose + Material 3 customer app for the QuickCart portfolio MVP — full demo shopping flow against the FastAPI backend.

## Open in Android Studio

1. **File → Open** → `products/quick-cart/mobile-customer`.
2. Gradle sync: **JDK 17**, AGP **8.7.2**, compile/target SDK **35**, min SDK **26**.
3. Start the QuickCart API on port **8006** (see repo `DEMO.md` / `backend`).
4. Run the **app** configuration on an emulator (recommended) or device.

### Gradle sync notes

- First open downloads Gradle **8.9** via the wrapper (`gradlew` / `gradlew.bat`).
- If sync fails, install **Android SDK 35** and set **Gradle JDK** to 17 in **Settings → Build → Gradle**.
- Cleartext HTTP is allowed in **debug** only (`app/src/debug/res/xml/network_security_config.xml`).

## API base URL

| Target | Base URL |
|--------|----------|
| Android emulator (default) | `http://10.0.2.2:8006/api/v1` |
| Same PC (browser/curl) | `http://localhost:8006/api/v1` |
| Physical device | `http://<LAN-IP>:8006/api/v1` (change `TokenStore.baseUrl` or prefs key `base_url`) |

## Demo credentials

| Field | Value |
|-------|--------|
| Email | `customer@demo.quickcart.local` |
| Password | `demo-password` |

Prefilled on the login screen. **Register (demo)** uses `POST /auth/register`. JWT is stored in **SharedPreferences** (`TokenStore`).

Coupon demo: `WELCOME50` on cart when subtotal ≥ ₹299.

## Screens & APIs

| Screen | Endpoints |
|--------|-----------|
| Login / Register | `POST /auth/demo-login`, `POST /auth/register` |
| Home | `GET /home` (store ETA, categories, trending) |
| Search | `GET /search`, `/search/suggestions`, `/search/popular` |
| Category | `GET /products?category_id=` |
| Product detail | `GET /products/{id}`, `PUT /cart/items` |
| Cart | `GET /cart`, qty via `PUT /cart/items` |
| Checkout | `GET /addresses`, `POST /orders` + `Idempotency-Key` |
| Orders | `GET /orders`, `GET /orders/{id}`, `GET /orders/{id}/tracking` |
| Profile | `GET /addresses`, logout clears token |

**Bottom nav:** Home · Search · Cart · Orders · Profile

Order tracking UI labels **simulated** events clearly (not live GPS).

## Build from CLI

```bash
cd mobile-customer
# Windows
gradlew.bat :app:assembleDebug
gradlew.bat :app:testDebugUnitTest
# macOS/Linux
./gradlew :app:assembleDebug
./gradlew :app:testDebugUnitTest
```

Requires JDK 17 and Android SDK (usually via Android Studio). If CLI builds fail with PKIX/SSL errors, use Android Studio sync (uses the IDE trust store).

## Project layout

```
mobile-customer/
  app/src/main/java/com/quickcart/customer/
    data/           ApiClient (HttpURLConnection), TokenStore, SearchHistoryStore, models
    domain/         CartDisplay, CustomerRoutes (unit tested)
    viewmodel/      MVVM + ViewModelProvider.Factory (no Hilt)
    ui/screens/     Login → checkout → tracking
    ui/components/  Sticky cart bar, product cards
    ui/theme/       Lime + coral Material 3 theme
```

Patterns mirror `mobile-delivery` and Inventory AI mobile: thin `ApiClient`, manual factories, no DI framework.

## Demo flow

1. Sign in with demo customer.
2. Home → category or product → add to cart (sticky summary on Home).
3. Cart → coupon preview → checkout → COD or simulated online.
4. Orders → open order → simulated tracking timeline.
5. Profile → saved addresses list → logout.