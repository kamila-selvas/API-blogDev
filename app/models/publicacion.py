"""
Entidad Publicacion y su máquina de estados.
Implementa las restricciones estrictas de base de datos:
(a) Clave foránea compuesta (categoria_id, sitio_id) hacia categorias
(b) Check constraint de coherencia temporal según el estado editorial.
"""
import enum
from sqlalchemy import (
    Column, Integer, String, Text, DateTime, ForeignKey,
    ForeignKeyConstraint, UniqueConstraint, CheckConstraint,
    Enum as SQLEnum
)
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.models.base import obtener_ahora_utc


class EstadoPublicacion(str, enum.Enum):
    BORRADOR = "BORRADOR"
    PUBLICADA = "PUBLICADA"
    ARCHIVADA = "ARCHIVADA"


class Publicacion(Base):
    __tablename__ = "publicaciones"

    publicacion_id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    sitio_id = Column(Integer, ForeignKey("sitios.sitio_id", ondelete="CASCADE"), nullable=False, index=True)
    categoria_id = Column(Integer, nullable=True, index=True)  # Opcional en borrador
    plantilla_id = Column(Integer, ForeignKey("plantillas.plantilla_id", ondelete="RESTRICT"), nullable=False, index=True)
    autor_id = Column(Integer, ForeignKey("usuarios.usuario_id", ondelete="RESTRICT"), nullable=False, index=True)

    titulo = Column(String(255), nullable=False)
    slug = Column(String(255), nullable=False)
    contenido = Column(Text, nullable=False)  # HTML saneado del editor enriquecido
    resumen = Column(Text, nullable=True)
    imagen_url = Column(String(500), nullable=True)

    estado = Column(
        SQLEnum(EstadoPublicacion, name="estado_publicacion_enum", native_enum=False),
        default=EstadoPublicacion.BORRADOR,
        nullable=False,
        index=True
    )

    created_at = Column(DateTime(timezone=True), default=obtener_ahora_utc, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=obtener_ahora_utc, onupdate=obtener_ahora_utc, nullable=False)
    published_at = Column(DateTime(timezone=True), nullable=True)
    archived_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        # Slug único por sitio
        UniqueConstraint("sitio_id", "slug", name="uq_publicacion_sitio_slug"),
        # Restricción (a): Clave foránea compuesta hacia categorias(categoria_id, sitio_id)
        ForeignKeyConstraint(
            ["categoria_id", "sitio_id"],
            ["categorias.categoria_id", "categorias.sitio_id"],
            name="fk_publicaciones_categoria_sitio",
            ondelete="RESTRICT"
        ),
        # Restricción (b): CHECK de coherencia de estados y marcas de tiempo
        CheckConstraint(
            "((estado = 'BORRADOR' AND published_at IS NULL AND archived_at IS NULL) OR "
            "(estado = 'PUBLICADA' AND published_at IS NOT NULL AND archived_at IS NULL) OR "
            "(estado = 'ARCHIVADA' AND published_at IS NOT NULL AND archived_at IS NOT NULL))",
            name="ck_publicacion_coherencia_estados"
        ),
    )

    # Relaciones
    sitio = relationship("Sitio", back_populates="publicaciones", overlaps="publicaciones,categoria")
    categoria = relationship(
        "Categoria",
        back_populates="publicaciones",
        foreign_keys=[categoria_id, sitio_id],
        overlaps="publicaciones,sitio"
    )
    plantilla = relationship("Plantilla", back_populates="publicaciones")
    autor = relationship("Usuario", back_populates="publicaciones")
    despliegues = relationship("Despliegue", back_populates="publicacion")
