# MEZON Enterprise 5.0 — Kilyonka sexi

**Branch:** `feature/mezon-enterprise-5-kilyonka`

**Release policy:** Development + staging only until explicit production deployment request. Existing feed, metal, grocery and all other store types keep their UI and database behavior.

## Implemented

1. **Smart Ishlab chiqarish 360°:** multi-material consumption transaction, roll output, cost ledger, idempotency and audit; isolated by store ID.
2. **Rulon QR-kodi:** printable SVG label and authenticated, store-isolated roll details. QR contains only a roll locator.
3. **Smart Tannarx Pro:** weighted average raw-material cost + labour, electricity, packaging, other costs; per-meter and per-square-metre result.
4. **Buyurtmalar rejalashtirish:** due date, assigned employee, optional note, overdue alert.
5. **Brak va chiqindi:** atomic decrease of roll length, estimated loss, waste recording in manufacturing transaction, audit.
10. **Smart Alerts:** low roll length, low materials, overdue orders; read-only panel. Thresholds are starter heuristics.
12. **Backup:** per-store manufacturing JSON export with schema/tenant validation. **Restore NOT implemented or verified.** This is not a complete PostgreSQL backup.

## Verified testing

Disposable SQLite and PostgreSQL integration suites; no connection to production; existing platform and Kilyonka suites run as separate workflows. PostgreSQL tests run against local ephemeral `mezon5_test` CI database only.

## Production release blockers

- Full offsite PostgreSQL physical/logical backup with retention and encryption, followed by **restore drill** on isolated database; currently not completed
- Financial reconciliation between material ledger, purchase invoices and cash transactions
- Business-level verification of raw materials, waste and scrap accounting in staging
- Verify browser QR print flow and PWA offline reconnection
- Super Admin feature toggles to be reviewed against all endpoints
- Code review + explicit production release approval

**IMPORTANT:** Do not claim real backup/restore readiness based on the JSON export check; do not push or auto-deploy this feature branch to production without approval.
