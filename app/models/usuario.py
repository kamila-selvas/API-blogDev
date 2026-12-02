"""
Entidad Usuario y definición de roles del sistema.
"""
import enum
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Enum as SQLEnum
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.models.base import obtener_ahora_utc


class RolUsuario(str, enum.Enum):
    ADMINISTRADOR = "ADMINISTRADOR"
    USUARIO = "USUARIO"


class Usuario(Base):
    __tablename__ = "usuarios"

    usuario_id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    nombre = Column(String(150), nullable=False)
    password_hash = Column(String(255), nullable=False)  # Nunca se expone en schemas de respuesta
    rol = Column(
        SQLEnum(RolUsuario, name="rol_usuario_enum", native_enum=False),
        default=RolUsuario.USUARIO,
        nullable=False
    )
    activo = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=obtener_ahora_utc, nullable=False)

    # Relaciones
    publicaciones = relationship("Publicacion", back_populates="autor")
    tokens_revocados = relationship("TokenRevocado", back_populates="usuario", cascade="all, delete-orphan")
