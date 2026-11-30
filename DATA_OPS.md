# QuickCart — Data operations (draft)

**Not legal advice.** This checklist does not claim GDPR, DPDP, or any certification. Have counsel review before a commercial launch.

## What the demo stores

- Customer accounts, phones, delivery addresses
- Orders, payments (simulated provider refs only — no card numbers)
- Delivery partner profiles and simulated tracking points
- Audit log of important business actions

## Export (pilot)

1. Postgres logical dump — [BACKUP.md](./BACKUP.md)
2. Admin order and inventory screens for operational review
3. Record who requested the export and when

There is no self-serve “download my data” button in the MVP.

## Deletion (destructive)

Prefer a **dedicated pilot database**. After a backup:

- Deactivate a user: set `users.is_active = false` (login stops issuing a usable session on the next request because inactive users are rejected)
- Full wipe: drop and recreate the database, then `alembic upgrade head`
- Do not run partial deletes across orders and inventory without a written plan — foreign keys and stock movements must stay consistent

## Retention (draft)

| Data | Suggestion |
|------|------------|
| Orders and payments | Pilot duration plus an agreed window |
| Addresses and profiles | Same as the account, or until deactivation plus window |
| Audit log | Keep for the pilot; do not truncate during an incident review |
| Demo seed | Local only — do not mix with pilot customers |

## Simulated systems

Refund status, OTP, and GPS are simulations. Do not tell a pilot customer these are live bank refunds or live fleet GPS.
