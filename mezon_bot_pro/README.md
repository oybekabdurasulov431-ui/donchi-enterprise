# MEZON BOT PRO 2.0

Railway Bun Function source snapshot. Existing lead and user tables, CRM endpoints and webhook verification preserved. New preference, draft and support tables are additive. Environment variables remain in Railway; no secrets here. GUIDE_POS_URL, GUIDE_STOCK_URL, GUIDE_DEBTS_URL and GUIDE_STAFF_URL optionally point to existing HTTPS video guides. Demo status is an application status, not account provisioning. Mini App opens existing authenticated MEZON website; no Telegram single sign-on. Admin command /support_admin lists recent questions. Status notifications are best effort. Test with real Telegram account before relying on production. 

## Video guides
Admin: /videos; upload a video with caption /video pos uz (topics pos, stock, debts, staff; uz or ru). Existing footage is not bundled. Video references persist in PostgreSQL.
