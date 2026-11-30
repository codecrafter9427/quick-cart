# QuickCart Delivery (Android M3)

Kotlin + Jetpack Compose delivery partner app for the QuickCart portfolio MVP.

## Open in Android Studio

1. **File → Open** and select this folder: `products/quick-cart/mobile-delivery`.
2. Let Gradle sync finish (JDK **17**, Android Gradle Plugin **8.7.2**, compile/target SDK **35**, min SDK **26**).
3. Start the QuickCart backend on port **8006** (see repo `DEMO.md`).
4. Run the **app** configuration on an emulator or device.

## API base URL

| Target | Base URL |
|--------|----------|
| Android emulator | `http://10.0.2.2:8006/api/v1` (default in app) |
| Backend on same PC (curl/browser) | `http://localhost:8006/api/v1` |
| Physical device | `http://<your-pc-lan-ip>:8006/api/v1` (override via `TokenStore` / future settings UI) |

Cleartext HTTP is allowed in **debug** only (`app/src/debug/res/xml/network_security_config.xml`).

## Demo login

| Field | Value |
|-------|--------|
| Email | `rider@demo.quickcart.local` |
| Password | `demo-password` |

JWT is stored in **SharedPreferences** (`TokenStore`) and sent as `Authorization: Bearer …`.

## Screens

| Screen | API |
|--------|-----|
| Login | `POST /auth/demo-login` |
| Home / availability | `GET /delivery/me`, `PATCH /delivery/me/availability` |
| Assignments | `GET /delivery/assignments` |
| Assignment detail | accept / reject / status updates, Maps intent |
| History | `GET /delivery/history` |
| Profile | `GET /delivery/me` |

UI shows **“Demo location — simulated”** on operational screens (tracking is not live GPS).

## Build from CLI

```bash
cd mobile-delivery
./gradlew :app:assembleDebug
./gradlew :app:testDebugUnitTest
```

Requires **JDK 17** and Android SDK (typically via Android Studio). First sync downloads Gradle **8.9** via the wrapper.

## Project layout

```
mobile-delivery/
  app/src/main/java/com/quickcart/delivery/
    data/          ApiClient, TokenStore, models
    domain/        PartnerStatusActions (unit tested)
    viewmodel/     MVVM + manual ViewModelFactory
    ui/screens/    Login, Home, Assignments, Detail, History, Profile
```

No Hilt — manual `ViewModelProvider.Factory` only. HTTP via `HttpURLConnection` (same pattern as Inventory AI mobile).

## Assign → deliver (demo)

1. Admin assigns a packed order to the rider (web admin or API).
2. Partner opens **Active assignments** → **Accept**.
3. **Mark picked up** → **Out for delivery** → **Mark delivered**.
4. Check **History** and earnings on **Home**.

If endpoints return 404, pull latest backend (`app/api/v1/delivery.py`) and re-seed.