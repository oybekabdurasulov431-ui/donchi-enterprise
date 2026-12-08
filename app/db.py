import os
from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker


def load_dotenv_file():
    env = Path(__file__).resolve().parents[1] / '.env'
    if env.exists():
        for line in env.read_text(encoding='utf-8').splitlines():
            if '=' in line and not line.lstrip().startswith('#'):
                key, val = line.split('=', 1)
                os.environ.setdefault(key.strip(), val.strip())


load_dotenv_file()
DATABASE_URL = os.environ.get('DATABASE_URL', 'sqlite:///./qandolat.db')
if os.environ.get('RAILWAY_ENVIRONMENT_ID') and DATABASE_URL.startswith('sqlite'):
    raise RuntimeError('Railway requires a persistent PostgreSQL DATABASE_URL, not ephemeral SQLite.')
kwargs = {'connect_args': {'check_same_thread': False}} if DATABASE_URL.startswith('sqlite') else {'pool_pre_ping': True}
engine = create_engine(DATABASE_URL, **kwargs)
if DATABASE_URL.startswith('sqlite'):
    @event.listens_for(engine, 'connect')
    def sqlite_fk(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute('PRAGMA foreign_keys=ON')
        cursor.close()

SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

class Base(DeclarativeBase):
    pass


def get_db():
    with SessionLocal() as db:
        yield db
