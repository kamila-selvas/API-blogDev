"""
Módulo de conexión y gestión de sesiones de base de datos con SQLAlchemy 2.x.
Garantiza soporte tanto para PostgreSQL como para SQLite con foreign keys activadas.
"""
from typing import Generator
import logging
import sqlite3
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker, Session, declarative_base
from app.core.config import settings

logger = logging.getLogger("cms_core.database")

Base = declarative_base()

# Configuración de argumentos del motor según el dialecto
connect_args = {}
engine_kwargs = {
    "echo": settings.DB_ECHO,
    "future": True
}

_db_url = settings.DATABASE_URL
if _db_url.startswith("postgresql+psycopg://"):
    _db_url = _db_url.replace("postgresql+psycopg://", "postgresql+psycopg2://", 1)
elif _db_url.startswith("postgres://"):
    _db_url = _db_url.replace("postgres://", "postgresql+psycopg2://", 1)
elif _db_url.startswith("postgresql://"):
    _db_url = _db_url.replace("postgresql://", "postgresql+psycopg2://", 1)

if _db_url.startswith("sqlite"):
    connect_args["check_same_thread"] = False
    engine_kwargs["connect_args"] = connect_args
else:
    # Configuración de pool robusta para PostgreSQL (ej. Neon serverless)
    engine_kwargs.update({
        "pool_pre_ping": True,
        "pool_size": 5,
        "max_overflow": 10
    })

engine = create_engine(_db_url, **engine_kwargs)


# Requisito explícito: Activar claves foráneas en SQLite durante pruebas y desarrollo local
@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    """Fuerza la activación de claves foráneas si el motor subyacente es SQLite."""
    if not isinstance(dbapi_connection, sqlite3.Connection):
        return  # PostgreSQL no entiende PRAGMA
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON;")
    except Exception:
        pass
    finally:
        cursor.close()


SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    expire_on_commit=False
)


def get_db() -> Generator[Session, None, None]:
    """Dependencia inyectable de FastAPI que provee una sesión de base de datos."""
    db: Session = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
