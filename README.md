# QuickCart

Portfolio quick-commerce MVP: single dark store, customer ordering, delivery partners, and admin ops — original branding and implementation (not a Blinkit clone). Local-first; **no paid APIs**.

## Architecture

| Layer | Tech | Port (local) |
|-------|------|----------------|
| API | FastAPI + SQLAlchemy 2.0 + Alembic | **8006** |
| Database | PostgreSQL 16 | **5438** (host) |
| Admin web | Next.js 15 + Tailwind | **3006** |
| Customer mobile | Kotlin + Jetpack Compose | Android Studio |
| Delivery mobile | Kotlin + Jetpack Compose | Android Studio |

**Milestone 6 (current, `0.6.0-m6`):** Pilot readiness docs — deploy, backup/restore, data-ops draft, and a startup guard that refuses weak JWT secrets when demo mode is off. This is not a production launch.

| Milestone | Focus |
|-----------|--------|
| M1 | Schema, demo JWT, seed |
| M2 | Catalog, cart, checkout, admin catalog APIs |
| M3 | Order FSM, delivery partner APIs + Android, admin assign |
| M4 | DemoAI + optional Ollama, admin AI console |
| M5 | CI, polish, customer Android, docs |
| M6 | Deploy, backup, data handling, pilot secret guard |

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
copy ..\.env.example .env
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

Open http://localhost:3006 — `admin@demo.quickcart.local` / `demo-password`.

### 4. Mobile apps (Android Studio)

- Customer: open `mobile-customer/` — emulator API `http://10.0.2.2:8006/api/v1`
- Delivery: open `mobile-delivery/` — same API base

### 5. Smoke / docs

- Health: `GET http://localhost:8006/health`
- Ready: `GET http://localhost:8006/ready`
- Meta: `GET http://localhost:8006/api/v1/meta`
- OpenAPI: http://localhost:8006/docs

```powershell
cd backend
pytest tests/ -q
```

## Demo credentials

Password for all: `demo-password`

| Role | Email |
|------|-------|
| Admin | `admin@demo.quickcart.local` |
| Customer | `customer@demo.quickcart.local` |
| Rider | `rider@demo.quickcart.local` |

## Docs

- [DEMO.md](DEMO.md) — end-to-end demo script
- [MVP_SPEC.md](MVP_SPEC.md) — acceptance criteria
- [DEPLOY.md](DEPLOY.md) — migrate, start, rollback (pilot, not GA)
- [BACKUP.md](BACKUP.md) — Postgres dump and restore
- [DATA_OPS.md](DATA_OPS.md) — export, deletion, retention draft
- [SECURITY.md](SECURITY.md) — portfolio security notes
- [docs/er-diagram.md](docs/er-diagram.md) — ER diagram
