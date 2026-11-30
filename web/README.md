# QuickCart Admin (M3)

Next.js 15 admin console for the QuickCart portfolio MVP — demo JWT login, catalog, orders, inventory, delivery partners, and fulfillment ops against the FastAPI backend.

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

## Pages (M3)

| Route | Purpose |
|-------|---------|
| `/` | Overview KPIs |
| `/products`, `/products/[id]` | Catalog |
| `/inventory` | Stock levels |
| `/orders`, `/orders/[id]` | Order board, status advance, partner assign, tracking timeline |
| `/deliveries` | Active delivery assignments |
| `/partners` | Delivery partner roster |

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

M3 backend endpoints may land in parallel — empty states and info banners are intentional until they exist.