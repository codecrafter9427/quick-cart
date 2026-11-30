# QuickCart — Backup and restore (local Postgres)

Docker volume: `quickcart_pgdata`. Host port **5438**. Database user/db: `quickcart`.

Create a `backups/` folder locally. Do not commit dump files.

## Dump (PowerShell)

```powershell
New-Item -ItemType Directory -Force backups | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmm"
docker compose exec -T db pg_dump -U quickcart -d quickcart > "backups/quickcart-$stamp.sql"
```

Custom format (better for `pg_restore`):

```powershell
docker compose exec -T db pg_dump -U quickcart -d quickcart --format=custom -f /tmp/quickcart.dump
docker compose cp db:/tmp/quickcart.dump "backups/quickcart-$stamp.dump"
```

## Restore

Plain SQL replaces objects only if the dump includes drops. Prefer a fresh database for a clean restore test:

```powershell
docker compose exec -T db psql -U quickcart -d quickcart -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
Get-Content backups\quickcart-YYYYMMDD.sql | docker compose exec -T db psql -U quickcart -d quickcart
```

Custom format:

```powershell
docker compose cp backups\quickcart-YYYYMMDD.dump db:/tmp/quickcart.dump
docker compose exec -T db pg_restore -U quickcart -d quickcart --clean --if-exists /tmp/quickcart.dump
```

## After restore

```powershell
cd backend
alembic upgrade head
```

Re-run `python seed.py` only when you want demo data again. Skip seed if the dump already contains pilot orders.

## Verified restore checklist

1. Dump before a migration or destructive test
2. Restore into a scratch database or after an explicit schema reset
3. `GET /ready` returns `database: ok`
4. A known order id from before the dump is readable
5. Record the dump file name and who took it

## Schedule (recommendation)

| Environment | Suggestion |
|-------------|------------|
| Local demo | Before risky migrations |
| Pilot | Daily dump, keep 7–14 days off the laptop, test restore monthly |
