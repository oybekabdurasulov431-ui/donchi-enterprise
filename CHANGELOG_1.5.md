# QANDOLAT PRO Enterprise 1.5 — Smart Factory

Based on Enterprise 1.4. All pre-existing 1.3/1.4 APIs retained; additive SQLAlchemy tables only.

## Implemented in 1.5

- Manufacturing board: batches, stages, assignee tasks, completion and audit.
- Cake Studio: cake design, inscription, weight, pickup time, linked original order.
- Ingredient forecast: recipe estimates for orders and planned batches, shortages. Warns about double counting if both represent the same work.
- Partner Pro: catalog and order request through hashed/rotatable partner token, owner approval creates an ordinary order, tenant checks.
- Driver route and settlement: dispatch sequencing and recorded collection totals, courier restriction. No GPS, maps or bank settlement integration.
- Product profitability: raw material plus recorded packaging per unit. NOT net profit; labor, energy, taxes, overhead not allocated.
- Quality Gate: failed quality control activates lot hold; held products conservatively blocked from deliveries/dispatch until owner/manager passes re-inspection. Expired finished lots also block pooled SKU stock when positive. No batch-specific stock ledger yet, so good units cannot be separated from bad units automatically.
- Backup Guard: PostgreSQL-only script to generate pg_dump custom archive, verify archive, optional isolated test restore and verification row. Scheduler / persistent encrypted storage / remote uploads MUST be configured separately; these are NOT deployed.
- Super Admin billing: plans and tenant subscription registry with audit, not integrated payment gateway or enforced seat limit.
- Responsive new Enterprise 1.5 screen, partner order request UI, existing 1.4 panel retained.

## Known limitations and production gates

- No real PostgreSQL integration restore tested; all 6 regression tests executed on temporary SQLite, isolated from Railway.
- Base.metadata.create_all adds tables but is not a replacement for a proper production migration plan.
- The existing legacy stock table pools all batches of a SKU. A conservative quarantine/expiry block is intentional; a batch-level FIFO stock ledger and reconciliation UI must come before claiming full traceability.
- Financial values are non-certified management estimates. Offline sync requires more conflict/idempotency testing before production.
- New code intentionally remains on a NON-production branch. No deployment, database mutation, cron scheduling or MEZON modifications.

## Run tests

    PYTHONPATH=. pytest -q tests
    node --check app/static/app.js
    node --check app/static/enterprise15.js
    node --check app/static/partner14.js

Use `/enterprise15` on a separately deployed test instance after login.
