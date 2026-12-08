"""Restore a QANDOLAT PG custom archive ONLY into an explicitly isolated test DB.

Usage:
  RESTORE_TEST_DATABASE_URL=postgresql://.../qandolat_restore_test_01 \
    python scripts/verify_restore_postgres.py backups/qandolat-full-....dump

Never restores to production; requires pg_restore on PATH. Requires a dedicated,
pre-created disposable test DB, NOT the production DB. Tables there are replaced.
"""
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit


def checked_url(value):
    value=value.replace('postgresql+psycopg://','postgresql://',1)
    u=urlsplit(value)
    if u.scheme not in ('postgresql','postgres') or not u.hostname or not u.path:
        raise ValueError('Separate PostgreSQL URL is required')
    return u


def verify(archive):
    archive=Path(archive).resolve()
    if not archive.is_file() or archive.stat().st_size<1000:
        raise SystemExit('Archive not found or too small')
    production=os.environ.get('DATABASE_URL','')
    testing=os.environ.get('RESTORE_TEST_DATABASE_URL','')
    if not testing or not production:
        raise SystemExit('Both DATABASE_URL and RESTORE_TEST_DATABASE_URL are required for a safe comparison')
    src,dst=checked_url(production),checked_url(testing)
    name=dst.path.lstrip('/')
    if not name.startswith('qandolat_restore_test_'):
        raise SystemExit('Refusing restore: destination DB name must begin qandolat_restore_test_')
    if (src.hostname,src.port or 5432,src.path)==(dst.hostname,dst.port or 5432,dst.path):
        raise SystemExit('Refusing restore to source database')
    subprocess.run(['pg_restore','--list',str(archive)],check=True,timeout=120,stdout=subprocess.DEVNULL)
    # --clean deletes existing objects INSIDE TEST database only. No db create/drop.
    subprocess.run(['pg_restore','--no-owner','--no-privileges','--clean','--if-exists',
                    '--exit-on-error','--dbname',testing,str(archive)],check=True,timeout=1200)
    subprocess.run(['psql',testing,'-X','-v','ON_ERROR_STOP=1','-c',
                    'SELECT count(*) AS user_count FROM users'],check=True,timeout=60,
                   stdout=subprocess.DEVNULL)
    print('RESTORE_TEST_OK: isolated PostgreSQL restore completed and users table queried')

if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('usage: python scripts/verify_restore_postgres.py PATH_TO_DUMP')
    verify(sys.argv[1])
