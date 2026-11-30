# QuickCart — Security notes (portfolio)

This is a **local portfolio MVP**, not a security certification or production deployment guide.

## What is intentionally demo-grade

- Demo JWT auth (`DEMO_MODE=true`) with shared demo passwords
- Simulated OTP (`DEMO_OTP_CODE`) — no SMS provider
- Simulated payments (`demo_pay`) — no card data
- Simulated delivery GPS — labeled in API/UI
- In-memory rate limits (per process, not distributed)

## Hardening already present

- Password hashing via PBKDF2 (stdlib)
- Consistent error envelope without stack traces to clients
- `DEMO_MODE=false` refuses weak/placeholder `JWT_SECRET` at startup
- Server-side cart pricing and inventory `FOR UPDATE` on order create
- Idempotency keys on order create
- AI cannot mutate inventory or orders (drafts + `requires_confirmation`)
- Request IDs on access logs (`X-Request-ID`)

## Operator checklist

1. Never commit `.env` or real secrets
2. Rotate `JWT_SECRET` before any shared/pilot environment
3. Keep `CORS_ORIGINS` tight outside localhost
4. Prefer `AI_PROVIDER=demo` unless you run local Ollama intentionally
5. Treat admin/partner demo accounts as public demo credentials

## M6 pilot notes

See [DEPLOY.md](./DEPLOY.md), [BACKUP.md](./BACKUP.md), and [DATA_OPS.md](./DATA_OPS.md).

- Startup refuses weak `JWT_SECRET` when `DEMO_MODE=false`
- Login and AI endpoints use in-process rate limits
- Order create is idempotent and inventory updates are locked in a transaction
- This document is a portfolio finding list, not a penetration test

## Out of scope

Production SSO, WAF, secrets manager, formal penetration testing, and a live payment or maps vendor.
