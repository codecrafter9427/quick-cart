# QuickCart

Portfolio quick-commerce MVP: single dark store, customer ordering, delivery partners, and admin ops — built as an original product alongside Inventory AI patterns (FastAPI, Alembic, demo JWT auth, consistent error shape).

## Architecture

| Layer | Tech | Port (local) |
|-------|------|----------------|
| API | FastAPI + SQLAlchemy 2.0 + Alembic | **8006** |
| Database | PostgreSQL 16 | **5438** (host) |
| Admin web | Next.js 15 + Tailwind | **3006** |
| Mobile | Kotlin + Jetpack Compose (customer + delivery apps) | M2–M3 |

**Milestone 4 (current):** `AIProvider` with offline `DemoAIProvider`, optional local Ollama, `/api/v1/ai/*` customer + admin + ops insights (draft replenishment requires confirmation; AI never mutates stock).

**Milestone 3:** Order lifecycle FSM, admin assign/cancel, delivery partner APIs, simulated customer tracking. Partner earnings demo: flat ₹30 per completed delivery.

**Milestone 2:** Catalog, search, addresses, cart with server-side pricing, coupons, transactional checkout/orders (idempotency, inventory lock), thin admin catalog APIs.

**Milestone 1:** Full relational schema, demo auth, seed data, health/readiness, `/api/v1/me`.

## Quick start

### 1. Database

```powershell
cd C:\Users\DinsLav\BusinessAI-Portfolio\products\quick-cart
docker compose up -d
```

### 2. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy ..\.env.example .env   # or use provided .env
alembic upgrade head
python seed.py
uvicorn app.main:app --host 0.0.0.0 --port 8006 --reload
```

### 3. Admin web

```powershell
cd web
copy .env.example .env.local
npm install
npm run dev
```

Open http://localhost:3006 — login `admin@demo.quickcart.local` / `demo-password`.

### 4. Smoke checks

- `GET http://localhost:8006/health`
- `GET http://localhost:8006/ready` (needs DB)
- `POST http://localhost:8006/api/v1/auth/demo-login` with `admin@demo.quickcart.local` / `demo-password`
- OpenAPI: http://localhost:8006/docs

### 5. Tests

```powershell
cd backend
pytest tests/ -q
```

Optional smoke (API must be running on 8006):

```powershell
python scripts/smoke_m2_order.py
python scripts/smoke_m3_delivery.py
```

Requires migrated + seeded database.

## Demo credentials

All demo users use password `demo-password`. See [DEMO.md](DEMO.md).

## Docs

- [DEMO.md](DEMO.md) — demo walkthrough
- [MVP_SPEC.md](MVP_SPEC.md) — product spec and M1 acceptance
- [docs/er-diagram.md](docs/er-diagram.md) — entity relationship diagram