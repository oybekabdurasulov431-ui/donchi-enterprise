# MEZON PostgreSQL backup job

Independent Railway cron job. Does not modify the app or database. Uses `pg_dump` in custom format, validates archive listing with `pg_restore -l`, uploads it to a private Railway S3-compatible bucket, and checks the uploaded object size.

Configure env vars: `DATABASE_URL` (Railway Postgres reference), `S3_ENDPOINT`, `S3_BUCKET`, `S3_REGION`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` (Railway Bucket references). Never store credentials in git.

Cron `0 17 * * *` is 22:00 in Uzbekistan (UTC+5). Railway cron jobs run in UTC.

Important: The job requires a successful first deployment and a confirmed `BACKUP_OK` log. A scheduled but untested job is not a verified backup. Use a separate restore test before relying on it. S3 storage and cron runtime incur Railway usage charges. No automatic retention deletion is enabled; configure lifecycle policy separately after testing.
