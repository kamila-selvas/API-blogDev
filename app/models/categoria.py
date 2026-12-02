"""
Entidad Categoria.
Regla R1: Cada categoría pertenece a un sitio específico y no puede cambiar de sitio.
"""
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, UniqueConstraint, Index, func
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.models.base import obtener_ahora_utc


class Categoria(Base):
    __tablename__ = "categorias"

    categoria_id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    sitio_id = Column(Integer, ForeignKey("sitios.sitio_id", ondelete="CASCADE"), nullable=False, index=True)
    nombre = Column(String(120), nullable=False)
    slug = Column(String(120), nullable=False)
    created_at = Column(DateTime(timezone=True), default=obtener_ahora_utc, nullable=False)

    __table_args__ = (
        # Unicidad de slug por sitio
        UniqueConstraint("sitio_id", "slug", name="uq_categoria_sitio_slug"),
        # Clave compuesta única que permite la clave foránea compuesta desde publicaciones
        UniqueConstraint("categoria_id", "sitio_id", name="uq_categoria_id_sitio_id"),
        # Restricción en la base de datos (R1): nombre único por sitio sin distinguir mayúsculas ni espacios sobrantes
        Index(
            "uq_categoria_sitio_nombre_normalizado",
            sitio_id,
            func.lower(func.trim(nombre)),
            unique=True
        ),
    )

    # Relaciones
    sitio = relationship("Sitio", back_populates="categorias")
    publicaciones = relationship("Publicacion", back_populates="categoria", overlaps="publicaciones,sitio")
