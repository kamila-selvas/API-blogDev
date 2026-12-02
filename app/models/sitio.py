"""
Entidad Sitio que representa un sitio web gestionado por el CMS (ej. BlogDev, Landing).
"""
from sqlalchemy import Column, Integer, String, DateTime, JSON
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.models.base import obtener_ahora_utc


class Sitio(Base):
    __tablename__ = "sitios"

    sitio_id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    nombre = Column(String(120), nullable=False)
    slug = Column(String(120), unique=True, nullable=False, index=True)
    url_destino = Column(String(255), nullable=True)
    configuracion = Column(JSON, default=dict, nullable=False)
    created_at = Column(DateTime(timezone=True), default=obtener_ahora_utc, nullable=False)

    # Relaciones
    categorias = relationship("Categoria", back_populates="sitio", cascade="all, delete-orphan")
    publicaciones = relationship("Publicacion", back_populates="sitio", cascade="all, delete-orphan")
    despliegues = relationship("Despliegue", back_populates="sitio", cascade="all, delete-orphan")
