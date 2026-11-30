# QuickCart M1 — Demo checklist

## Prerequisites

- [ ] `docker compose up -d` — Postgres healthy on port **5438**
- [ ] `alembic upgrade head` in `backend/`
- [ ] `python seed.py` in `backend/`
- [ ] API running: `uvicorn app.main:app --port 8006`

## Health & readiness

| Step | Request | Expected |
|------|---------|----------|
| Liveness | `GET /health` | `200`, `service: quickcart` |
| Readiness | `GET /ready` | `200`, `database: ok` |

## Auth (demo)

| Step | Request | Expected |
|------|---------|----------|
| Admin login | `POST /api/v1/auth/demo-login` `{ "email": "admin@demo.quickcart.local", "password": "demo-password" }` | `200`, JWT, `role: admin` |
| Customer login | Same with `customer@demo.quickcart.local` | `role: customer` |
| Partner login | `rider@demo.quickcart.local` | `role: delivery_partner` |
| Bad password | Wrong password | `401`, `error.code: invalid_credentials` |
| Current user | `GET /api/v1/me` + `Authorization: Bearer <token>` | Profile JSON |
| Register (demo) | `POST /api/v1/auth/register` | `201`, new customer + token |
| OTP request | `POST /api/v1/auth/otp/request` `{ "phone": "+919876543210" }` | Message + demo OTP hint |
| OTP verify | `POST /api/v1/auth/otp/verify` `{ "phone": "+919876543210", "otp": "123456" }` | JWT for customer |

## Seed verification (DB / future APIs)

After `python seed.py`:

- [ ] Store **QuickCart Koramangala** (`QC-KOR`)
- [ ] 8 categories, 50+ products, inventory rows (some low stock)
- [ ] Coupons `WELCOME50`, `SAVE20`
- [ ] Sample orders: placed, confirmed, out_for_delivery, delivered, cancelled
- [ ] Customer cart with items
- [ ] Audit log entry `seed.completed`

Re-running seed skips if `admin@demo.quickcart.local` already exists.