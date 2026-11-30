# QuickCart — Deploy, migrate, rollback (portfolio pilot)

This is **ops guidance for a controlled pilot**, not a claim of production-grade or GA readiness. Payments, OTP, and GPS remain **simulated**.

## Environments

| Mode | `DEMO_MODE` | Notes |
|------|-------------|--------|
| Local demo | `true` | Placeholder `JWT_SECRET` allowed; seed users |
| Pilot / prod-like | `false` | App **refuses to start** if `JWT_SECRET` is a known placeholder or shorter than 32 characters |

Copy `.env.example` → `.env` and `backend/.env`. Never commit real secrets.

### Required env (pilot)

- `DATABASE_URL`
- `JWT_SECRET` (≥32 characters, unique)
- `JWT_ACCESS_TOKEN_HOURS` (recommend `8`)
- `CORS_ORIGINS` (exact admin origin)
- `DEMO_MODE=false` only after secrets are real
- `AI_PROVIDER=demo` unless you intentionally run local Ollama
- Optional: `LOGIN_RATE_LIMIT_PER_MINUTE`, `AI_RATE_LIMIT_PER_MINUTE`, `MIN_ORDER_AMOUNT`

## Database

```powershell
docker compose up -d
docker compose ps
```

Host port **5438** → container `5432`. Volume: `quickcart_pgdata`.

## Migrations

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
```

### Rollback

There is a single foundation revision (`001_m1_foundation`) that creates the schema via model metadata. Downgrade drops all tables:

```powershell
alembic downgrade -1
```

**Take a dump before any downgrade.** See [BACKUP.md](./BACKUP.md).

Do not run `python seed.py` against a pilot database that holds real customer orders. Seed is for the local demo only (it skips when the admin user already exists, and may still insert a packed demo order).

## Application

```powershell
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8006
```

Checks:

- `GET /health` — process up
- `GET /ready` — database reachable
- `GET /api/v1/meta` — version and milestone

Admin web (separate process):

```powershell
cd web
npm run build
npm run start
```

Default UI port **3006**. Set `NEXT_PUBLIC_API_BASE_URL` to the API origin the browser can reach.

## Android

Customer and delivery apps are local Studio builds. Point them at the pilot API over HTTPS before any shared device test. Emulator default `http://10.0.2.2:8006` is for local demo only.

## What a pilot must still label honestly

- Payments are `demo_pay` (COD or simulated online), not a card processor
- OTP is a fixed demo code when `DEMO_MODE=true`; disable demo auth for a real pilot
- Delivery coordinates are simulated unless a real location provider is added later
- AI drafts never change stock or orders
