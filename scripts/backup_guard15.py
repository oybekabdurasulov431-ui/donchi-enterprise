"""QANDOLAT PRO backup guard. Run from a scheduler with durable BACKUP_DIR.

Never run on Railway's ephemeral container filesystem. DB must be PostgreSQL.
To verify a real restore, set RESTORE_TEST_DATABASE_URL to an isolated, disposable
qandolat_restore_test_* database. Backup + restore results are recorded in DB.
This script does NOT configure a cron itself and does NOT upload externally.
"""
import os,sys,subprocess
from pathlib import Path
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

def run():
    url=os.getenv('DATABASE_URL','')
    if not url.startswith(('postgres://','postgresql://','postgresql+psycopg://')):
        raise SystemExit('Guard requires PostgreSQL DATABASE_URL')
    if os.getenv('BACKUP_PERSISTENT_STORAGE_CONFIRMED')!='YES':
        raise SystemExit('Set BACKUP_PERSISTENT_STORAGE_CONFIRMED=YES only with persistent encrypted backup storage')
    dest=os.getenv('BACKUP_DIR','')
    if not dest or not Path(dest).is_absolute():
        raise SystemExit('BACKUP_DIR absolute persistent mount path required')
    from scripts.backup_postgres import main as make_backup
    directory=Path(dest)
    existing=set(directory.glob('qandolat-full-*.dump')) if directory.exists() else set()
    make_backup()
    created=sorted(set(directory.glob('qandolat-full-*.dump'))-existing)
    if not created:
        raise SystemExit('No new backup file created')
    archive=created[-1]
    restored=False
    result='archive_ok'
    detail='Archive readable; restore test not configured'
    try:
        if os.getenv('RESTORE_TEST_DATABASE_URL'):
            from scripts.verify_restore_postgres import verify
            verify(str(archive))
            restored=True
            result='ok'
            detail='Archive restored to isolated disposable test database'
    except Exception as exc:
        result='failed';detail=('Restore test error: '+type(exc).__name__)[:195]
        raise
    finally:
        from app.db import SessionLocal,Base,engine
        from app.models import BackupVerification
        from app.main import uid
        Base.metadata.create_all(engine)
        with SessionLocal() as db:
            db.add(BackupVerification(id=uid(),backup_label=archive.name,restored_to_test=restored,result=result,detail=detail))
            db.commit()
    print('BACKUP_GUARD_RESULT',result,archive.name)

if __name__=='__main__':run()
