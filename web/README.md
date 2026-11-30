# QuickCart Admin (M3 + M4 AI · M5 UI polish)

Next.js 15 admin console for the QuickCart portfolio MVP — demo JWT login, catalog, orders, inventory, delivery partners, fulfillment ops, and on-demand AI insights against the FastAPI backend.

**M5 polish:** brand-first login (teal/lime), KPI cards with last-refreshed and deep links, sticky table headers, clearer empty/error states, focus rings, and light motion — no API contract changes.

## Prerequisites

- Node.js 20+
- QuickCart API on **port 8006** (see repo root `README.md` for migrate/seed/uvicorn)

## Setup

```bash
cd web
cp .env.example .env.local
npm install
```

`NEXT_PUBLIC_API_BASE_URL` defaults to `http://localhost:8006/api/v1`.

## Run

```bash
npm run dev
```

Open **http://localhost:3006**

### Demo login

- Email: `admin@demo.quickcart.local`
- Password: `demo-password`

## Scripts

| Script        | Purpose                          |
|---------------|----------------------------------|
| `npm run dev` | Dev server on port **3006**      |
| `npm run build` | Production build               |
| `npm run typecheck` | `tsc --noEmit`             |
| `npm run lint` | ESLint (Next.js config)        |

## Pages

| Route | Purpose |
|-------|---------|
| `/` | Overview KPIs |
| `/products`, `/products/[id]` | Catalog |
| `/inventory` | Stock levels |
| `/orders`, `/orders/[id]` | Order board, status advance, partner assign, tracking timeline |
| `/deliveries` | Active delivery assignments |
| `/partners` | Delivery partner roster |
| `/ai` | M4 AI ops console — tabbed insights with Run per endpoint |

### AI console (`/ai`)

Sidebar **AI** opens the ops console. Each tab maps to `POST /api/v1/ai/<name>` with body `{}` unless you extend the client later.

| Tab | Endpoint |
|-----|----------|
| Demand | `POST /ai/demand-insights` |
| Sales | `POST /ai/sales-summary` |
| Low stock | `POST /ai/low-stock` |
| Performance | `POST /ai/product-performance` |
| Replenishment draft | `POST /ai/replenishment-draft` |
| Delivery workload | `POST /ai/delivery-workload` |
| Bottlenecks | `POST /ai/ops-bottlenecks` |

Responses use `{ result, explanation, sources, requires_confirmation }`. The UI surfaces **explanation** first, renders **result** as a table (when row-shaped) or pretty JSON, lists **sources**, and shows an amber banner when `requires_confirmation` is true (draft replenishment — no automatic inventory or order changes).

Use `postAi(path, body?)` from `src/lib/api.ts`. Until backend routes exist, **404/501** show an info banner instead of crashing the page.

## API expectations

The UI calls these routes when available and shows clear messages on **404/501**:

- `POST /auth/demo-login`
- `GET /me`
- `GET /products`, `GET /products/{id}`
- `POST /admin/products` (optional create)
- `GET /categories`
- `GET /orders`, `GET /orders/{id}`, `GET /orders/{id}/tracking`
- `POST /admin/orders/{id}/status`, `POST /admin/orders/{id}/assign`
- `GET /admin/inventory`
- `GET /admin/delivery-partners`, `GET /admin/deliveries`
- `POST /ai/demand-insights`, `POST /ai/sales-summary`, `POST /ai/low-stock`, `POST /ai/product-performance`, `POST /ai/replenishment-draft`, `POST /ai/delivery-workload`, `POST /ai/ops-bottlenecks`

M3/M4 backend endpoints may land in parallel — empty states and info banners are intentional until they exist.