# MEZON 4.0 — Enterprise Controls

**Status:** development branch, **not merged**, **not deployed**. Never run migrations against production for testing.

## Chosen modules / delivery plan

| Module | Current implementation | Remaining work before production |
|---|---|---|
| 1. Whole receipt cancellation | Transactional `/api/v10/sales/{id}/void`, stock restoration, finance reversal, audit, filtered reports. Refuses receipts with previous returns or ambiguous customer debt repayments | Test mixed/cash/card and cross-branch scenarios on disposable PostgreSQL; bank card refunds are recorded, not executed |
| 2. Smart Kassa 360° | Existing cashier shifts and refund cash ledger retained, voided receipts excluded from shift transaction count | Cash transfers/inkassatsiya, bank reconciliation, approvals and locked shifts |
| 3. Qarz Daftari Pro | Existing customer ledger/credit limits, reversal-safe debt balance | Tie debt repayments to each sale, repayment schedules and cross-period reconciliation |
| 4. Product 360° | New `/api/v10/products/{id}/overview`, per-branch stock and active sales; UI | Supplier-lot lineage and cost history |
| 5. Korxonalar 360° | Existing supplier companies, purchases, bills, payments, returns retained | Delivery status, complete reconciliation of supplier advances and returns |
| 6. Audit Center | New scoped and paginated `/api/v10/audit`, existing immutable activity rows, new cancellation/davomat events | Dedicated audit retention and export policies |
| 7. Offline POS | Existing IndexedDB outbox and idempotent receipts retained | Offline conflict testing, payment refunds remain online-only |
| 12. Employee controls | Existing role permissions plus new daily check-in/check-out API/UI and attendance table | Payroll, schedule and payroll approvals |
| 14. MEZON AI | Read-only, database-grounded KPI answers in `/api/v10/ai/summary` | Real LLM agent not installed; add permission-gated questions with strict tools and verification |
| 15. Backup Center | Safe owner-only database record counts; owner JSON export now includes cancelled receipts, return lines, pricing rules and attendance | Configure encrypted scheduled PostgreSQL backups + automatic restore tests; `backup_verified=false` until independently verified |

## Non-negotiable safety rules

1. Production `main` and Railway PostgreSQL are not changed until all checks pass and user requests deployment.
2. No hard-delete of receipts. Voids are atomic, auditable and excluded from operational totals; raw history stays in full backup export.
3. Every API verifies authenticated store and role on the server; the UI is not a security boundary.
4. Use `mezon_sale_voids` only for original whole-receipt voids. Existing partial returns follow the existing refund flow.
5. A payment already allocated ambiguously to customer-level credit requires explicit manual reconciliation. Never silently guess which receipt a payment belongs to.
6. Bank card refunds are *not* executed by this software; staff must process the bank refund separately and reconcile it.
7. A `SUCCESS` CI result on SQLite does not prove PostgreSQL compatibility. Test with a separate staging database; take a backup before considering production.

## Test and release gates

- Python compile and JavaScript syntax checks
- Automated isolated SQLite integration: sale, void, stock, customer debt, shift cash, idempotency, audit, attendance and full export
- Existing repository handler/browser regression
- PostgreSQL staging run with different store types, no production data
- Restore drill of a staging backup, documented outcome
- Review PR and merge only after all checks pass
