# QuickCart 2.0 — Roadmap

Status: **proposal, not started.** 2.0 feature work starts only after QuickCart 1.1 acceptance is met and `QUICKCART_1_1_BASELINE.md` exists. This document is the architecture and module plan to approve before that work.

1.1 stays a single store with roles `customer`, `delivery_partner`, and `admin`. 2.0 is the multi-store platform. It stays one FastAPI application, one PostgreSQL database, and the same Next.js admin plus Android clients. No microservices, no paid maps, no paid AI, no copied Blinkit, Zepto, or Instamart branding.

## Why the current architecture can carry 2.0

What already fits:

- `orders.store_id` and `inventories (store_id, product_id)` already scope stock and orders to a store. The gap is that seed and checkout always use one store, and nothing selects a store from an address.
- `UserRole` is a string enum. New roles can be added without a new auth service. Authorization must stay in FastAPI dependencies, not in hidden nav links.
- `inventory_movements` is the start of a ledger. 1.1 uses it for place, cancel, and adjust. 2.0 extends reason codes. It should not create a second stock table.
- `audit_logs` already records actor, action, and entity. 2.0 keeps writing that in the same transaction.
- `AIProvider` with `DemoAIProvider` and optional Ollama explanation polish is the extension point. Financial and stock facts stay in SQL.

What cannot be stretched as-is:

- Alembic revision `001_m1_foundation` calls `Base.metadata.create_all()`. 2.0 needs real upgrade revisions. The 1.1 coupon and assignment changes should already have started that habit.
- `reserved_quantity` is not a hold. 2.0 picking and substitutions need an order-item state and a movement reason, not a silent integer.
- Rejected assignments were deleted before 1.1-C. Batching and SLA reports need every assignment row kept.
- `OrderOut` has no human order number, no item-level status, and no substitution record.
- `notifications` is a seeded table with no router.
- There is no job runner. ETA, SLA, and forecast refresh must not block the request. Start with a database job table polled by the API process. Add a separate worker only if a measured backlog requires it.
- Coupons have no redemption table until 1.1-B, and no per-customer or campaign scope.
- Payments are one row per order on `demo_pay`. Wallet, refunds, and loyalty need their own ledgers. They must not overload `payments.status`.
- Admin KPIs are summed in the browser from order and inventory list payloads. 2.0 reports query the database.

Decision: remain a modular monolith. Packages under `backend/app/services/` and `backend/app/api/v1/`. One new Android app, `mobile-picker`, following the customer and delivery apps (Compose, HttpURLConnection, manual ViewModels) unless 1.1 has already changed that stack.

## Roles and permissions

Add roles only when the module that uses them lands. Each route checks a permission, not “any logged-in user” and not a hidden button.

| Role | First module | May do |
|------|----------------|--------|
| `customer` | existing | Own cart, orders, wallet, tickets |
| `delivery_partner` | existing, then advanced delivery | Own assignments and proofs |
| `picker` | picker app | Picking queue for assigned stores only |
| `store_manager` | multi-store | One store’s queue, staff, and stock |
| `inventory_manager` | multi-store transfers | Stock and transfers for allowed stores |
| `support_agent` | support | Tickets, notes, refund requests. Cannot post a refund without the refund service |
| `ops_manager` | delivery + reports | Assign, SLA, store performance. No price edits |
| `admin` | existing | Platform-wide, including role assignment |

Implement `role_permissions` (role, permission key) and `user_store_access` (user, store). A store manager’s query always filters on allowed store ids. Platform admin bypasses that filter in the dependency, not by a special case scattered through handlers.

Customer, partner, and admin passwords and demo login stay for local demo. New demo users are fictional and seeded.

## Shared model changes (module 0)

Land this before feature modules. It is still 2.0 work, after the 1.1 freeze.

- Alembic upgrades only. No more `create_all` as the only migration.
- `stores`: `is_open`, `capacity_orders` (open order cap), service radius or service postal codes, timezone.
- `store_service_areas` or postal-code rows. 1.1’s single-store check becomes “which open stores cover this postal code or distance, and have stock.”
- `order_items`: `status` (`pending`, `picked`, `missing`, `substituted`, `packed`), `fulfilled_quantity`, `substituted_product_id`. Original `product_id`, `unit_price`, and `quantity` stay as ordered.
- `orders`: optional `order_number` (unique, generated), `slot_start` / `slot_end` nullable, `fulfillment_store_id` if it must ever differ from `store_id` (default: one column, `store_id`, is the fulfilling store).
- `delivery_assignments`: keep rejected and failed rows; add `batch_id` nullable, `failure_reason`, `proof_note`.
- `inventory_movements.reason` gains `transfer_out`, `transfer_in`, `pick_adjust`, `substitution`.
- Do not introduce `reserved_quantity` holds in module 0 unless a module below has a failing test that needs a hold. Picking still decrements only through movements.

API: new routes under `/api/v1`. Do not break 1.1 clients. Additive fields on existing responses are allowed. Removing or renaming `OrderOut` fields is not.

## Modules

Each module is independently testable. Run the 1.1 pytest suite plus that module’s tests before starting the next. A module is done only when its API tests pass and the UI path in the table was exercised.

### Module 1 — Multi-store

Requirements: more than one fulfillment location; stock per store; open/closed and capacity; address picks a store; orders stay on that store; transfers; a store performance page fed by SQL.

Server:

- Checkout chooses a store that is open, under capacity, serviceable for the address, and has every cart line in stock. Tie-break by distance using store and address coordinates. If none qualify, return `no_serviceable_store`. The client does not send the winning store except as a hint that the server rechecks.
- Cart remains one store at a time. Changing address recomputes the store and reprices on the server.
- Transfer: one transaction, `transfer_out` and `transfer_in` movements, source cannot go negative.
- Store dashboard: orders today, open orders, low stock, cancellation count. Queries, not hardcoded cards.

Admin UI: store list and edit, per-store inventory, transfer form, performance page. This is the first new admin area after 1.1. It is in scope for 2.0 only.

Tests: two stores; postal code maps to store A; insufficient stock at A falls through to B; closed store excluded; transfer balances; customer of store A cannot read store B’s inventory.

### Module 2 — Picker and packer

New app `mobile-picker`. Role `picker`.

Flow: login → queue of `confirmed` orders for the picker’s stores → accept → lines grouped by product → mark picked, missing, or substituted → pack → handover sets the order `packed` and allows delivery assignment.

Rules:

- Substitution inserts the replacement on the order item and does not change the charged unit price until a support or admin price adjustment exists. Customer approval is a status `substitution_requested` / `substitution_accepted` / `substitution_rejected` on the item. Rejected substitution follows the partial-fulfillment path in module 5, not a silent delete.
- Barcode is an optional string match against `products` barcode if that column is added. Absence of a barcode is allowed. Do not pretend a scanner SDK is certified.
- Metrics: pick duration and lines short. Computed from timestamps on the pick session.

Tests: picker cannot open another store’s order; packed handover is idempotent; missing line remains in history.

### Module 3 — Advanced delivery

Builds on 1.1 assignment history.

- Auto-offer: first available partner under a configurable max open assignments, still overridable by admin manual assign.
- Batch: one partner, several orders, explicit sequence integers. No external routing API. Sequence is nearest-neighbor over store and address coordinates, labeled as an estimate.
- ETA: store prep minutes plus a distance estimate. Persist the inputs. Do not call it live traffic.
- SLA: promised time versus delivered time, from `delivery_tracking_events` and order timestamps.
- Exceptions: `failed` assignment with a reason (`partner_unavailable`, `customer_unreachable`, `damaged`). Order does not jump to `delivered`.
- Proof of delivery: note plus optional photo URL string. No binary media service in the first slice. Coordinates remain `is_simulated=true` until a real location update from the device is stored on a timer and the flag is set false only for those rows.
- Workload page: open assignments per partner, from the database.

Tests: auto-assign skips an unavailable partner; reject keeps history (1.1) and the offer can move; failed delivery does not capture a second COD payment.

### Module 4 — Customer experience

Server-owned money and eligibility. The app displays what the API returns.

| Feature | Data | Rule |
|---------|------|------|
| Wishlist, shopping lists, recently viewed | New tables keyed by user | Recently viewed writes on product GET from the app. Local search history can stay. |
| Repeat order | Existing reorder API | App entry plus the 1.1 reorder behavior. |
| Delivery slots | `orders.slot_start/end`, slot templates per store | Capacity checked in the order transaction. |
| Substitution approval | Module 2 item states | Customer accept/reject endpoints. |
| Gift order | `is_gift`, recipient name, message on the order | No separate payment. |
| Ratings | `product_reviews` unique per user and product, only after `delivered` | Average is a query. |
| Wallet | `wallet_accounts`, `wallet_entries` (credit, debit, refund, adjustment) with balance = sum of entries | No balance column updated outside the entry insert. |
| Loyalty | `loyalty_accounts`, `loyalty_entries` | Points change only through entries. Earn on `delivered`. |
| Membership | `membership_plans`, `user_memberships` | Benefits are data the pricing service reads. The app does not compute discounts. |
| Personalized offers | Read-only list from active campaigns the user qualifies for | Redemption still goes through the coupon/campaign service. |
| Notification preferences | Columns or rows per channel | In-app rows in `notifications` plus a `GET/POST` router. No push provider. |

Tests: wallet cannot go negative; two concurrent debits cannot overspend; review rejected before delivery; slot over capacity rejected; loyalty earn once per order.

### Module 5 — Support and exceptions

Tables: `support_tickets` (category, priority, status, order_id, assignee), `ticket_messages` (public vs internal).

Categories include missing item, damaged item, cancellation request, refund request, and delivery issue.

Workflows, each an explicit status change plus audit:

- Out of stock at pick → item `missing`, ticket optional, partial total recomputed server-side.
- Substitution rejected → item stays unfulfilled or reverts, charge follows fulfilled lines only. Refund entry if payment was captured for the difference.
- Partial fulfillment → order can still be `packed` with short lines. Customer total matches fulfilled lines plus delivery and tax, recomputed in `pricing.py`.
- Partner unavailable → assignment `failed`, order returns to `packed`.
- Failed delivery and unreachable customer → assignment `failed`, order not `delivered`, COD not captured.
- Damaged or missing after delivery → ticket, refund request. Posting a refund writes a wallet entry or sets the payment refund amount through one refund function. Support UI cannot update `payments` directly.

Reports: open tickets, median time to resolve, from ticket timestamps.

Tests: customer sees only their tickets; internal notes are absent from the customer payload; refund function is the only writer of refund ledger rows; partial reprice matches a fixture.

### Module 6 — Promotions and loyalty admin

This is the admin module 1.1 deliberately skipped.

- Coupon CRUD on the existing `coupons` row, plus the 1.1 redemption table.
- Campaigns: product or category scope, minimum order, global usage limit, per-customer limit.
- Referral code: one redemption per new user, recorded like a coupon redemption.
- Loyalty configuration: points per rupee, and membership benefit rows.
- All discounts go through `validate_coupon` / campaign pricing inside order create. Lock the coupon or campaign row. Unique redemption prevents double use. Concurrent requests: one succeeds, the other gets a limit error.

Tests: per-customer limit, expired campaign, category scope, duplicate referral, concurrent redemptions.

### Module 7 — Reports

Replace browser-side KPI sums and the disabled Reports link.

Each figure is a SQL aggregate over orders, payments, order items, movements, assignments, tickets, or redemptions:

- GMV (sum of order totals placed), net revenue (delivered, minus refunds).
- Average order value, repeat purchase rate (users with more than one delivered order).
- Cancellation rate, refund rate.
- Product demand (units ordered), store performance, on-hand versus reorder.
- Wastage and expiry only if movement reasons or expiry dates exist. Do not show a wastage chart of zeros. If expiry is not collected, the report says the data is not captured.
- Picker duration, delivery on-time rate, coupon redemption counts, repeat rate by cohort week.

No demo constants in the report service. Tests seed rows and assert the totals.

### Module 8 — AI on top of the ledgers

Keep `DemoAIProvider` as the default. Ollama may rewrite explanation text only. No paid AI APIs.

| Area | Reads | Must not do |
|------|--------|-------------|
| Recommendations, natural-language search, lists, meals, substitutions | Orders, views, catalog | Change the cart price or insert orders |
| Forecast, replenishment, stockout explanation, anomaly notes, store summary | Movements and orders | Post an inventory adjustment |
| Workload, bottlenecks, assignment suggestion, pick metrics | Assignments and pick sessions | Assign a partner or mark delivered |
| Ticket draft, classification, summary, suggested resolution | Ticket text | Refund, cancel, or edit payment |

Consequential actions stay behind the existing human confirm path used by replenishment (`requires_confirmation`). Responses label model text as a recommendation and numbers as query results. Deterministic totals always come from the report and pricing services.

Tests: AI endpoints leave stock, payments, and refunds unchanged; a recommendation payload cannot be posted back as an adjustment without the confirm route.

## Suggested build order

1. Module 0 schema, permissions, migrations.
2. Module 1 multi-store (everything else hangs off the store).
3. Module 2 picker.
4. Module 3 delivery.
5. Module 5 exception and refund core (partial fulfillment) before wallet marketing features that depend on refunds.
6. Module 4 customer experience, wallet, and loyalty entries.
7. Module 6 promotion admin, using the redemption rules from 1.1 plus per-customer limits.
8. Module 7 reports.
9. Module 8 AI.

Regression: full backend pytest after each module, plus the 1.1 browse-to-deliver script on the original demo store so the single-store path still works.

## Documentation when 2.0 work actually starts

Update, do not replace history:

- `QUICKCART_TECHNICAL_ARCHITECTURE.md` after module 0 and after each module that changes tables.
- `QUICKCART_FEATURE_INVENTORY.md` status lines.
- API notes for new routes.
- A short `QUICKCART_2_0_VERIFICATION.md` per module: tests run, UI path tried, limitations.

## Still out of scope

Paid map, SMS, push, and payment gateways. Live GPS unless a real update loop exists and is labeled per event. Anonymous storefront. Microservices. Copying another quick-commerce brand’s UI.
