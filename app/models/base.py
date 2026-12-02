"""
Modelo base y utilidades compartidas para las entidades SQLAlchemy.
"""
from datetime import datetime, timezone
from sqlalchemy import Column, DateTime
from app.core.database import Base


def obtener_ahora_utc() -> datetime:
    """Devuelve la fecha y hora actual en zona horaria UTC explícita."""
    return datetime.now(timezone.utc)
