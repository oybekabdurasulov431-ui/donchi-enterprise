"""Create and verify a PostgreSQL custom-format backup.

Requires local pg_dump/pg_restore binaries compatible with the source server.
For hosted deployments, upload the resulting archive to external storage;
Railway container filesystem is ephemeral.
"""
import os
import subprocess
from pathlib import Path
from datetime import datetime, timezone


def main():
    dburl=os.environ.get('DATABASE_URL','')
    if not dburl.startswith(('postgres://','postgresql://','postgresql+psycopg://')):
        raise SystemExit('DATABASE_URL must be a PostgreSQL URL, not SQLite')
    url=dburl.replace('postgresql+psycopg://','postgresql://',1)
    backup_dir=Path(os.environ.get('BACKUP_DIR','./backups')).resolve()
    backup_dir.mkdir(parents=True,exist_ok=True)
    target=backup_dir / ('qandolat-full-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.dump')
    subprocess.run(['pg_dump','--format=custom','--no-owner','--no-privileges','--file',str(target),url],check=True,timeout=600)
    subprocess.run(['pg_restore','--list',str(target)],stdout=subprocess.DEVNULL,check=True,timeout=90)
    if target.stat().st_size<1000:
        raise SystemExit('Backup unexpectedly small; inspect DB and output.')
    print('BACKUP_OK',target.name,'bytes=',target.stat().st_size)
    print('Note: copy archive to external encrypted storage; do not trust ephemeral container storage.')

if __name__=='__main__':main()
