"""
Entidad Despliegue para registrar solicitudes de generación y compilación de sitios (API 2).
"""
import enum
from sqlalchemy import (
    Column, Integer, String, Text, DateTime, ForeignKey,
    Enum as SQLEnum
)
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.models.base import obtener_ahora_utc


class MotivoDespliegue(str, enum.Enum):
    PUBLICACION = "PUBLICACION"
    EDICION = "EDICION"
    ARCHIVADO = "ARCHIVADO"
    MANUAL = "MANUAL"


class EstadoDespliegue(str, enum.Enum):
    SOLICITADO = "SOLICITADO"
    EN_PROCESO = "EN_PROCESO"
    COMPLETADO = "COMPLETADO"
    FALLIDO = "FALLIDO"


class Despliegue(Base):
    __tablename__ = "despliegues"

    despliegue_id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    sitio_id = Column(Integer, ForeignKey("sitios.sitio_id", ondelete="CASCADE"), nullable=False, index=True)
    publicacion_id = Column(Integer, ForeignKey("publicaciones.publicacion_id", ondelete="SET NULL"), nullable=True, index=True)

    motivo = Column(
        SQLEnum(MotivoDespliegue, name="motivo_despliegue_enum", native_enum=False),
        nullable=False
    )
    solicitado_por = Column(Integer, ForeignKey("usuarios.usuario_id", ondelete="RESTRICT"), nullable=False)
    estado = Column(
        SQLEnum(EstadoDespliegue, name="estado_despliegue_enum", native_enum=False),
        default=EstadoDespliegue.SOLICITADO,
        nullable=False,
        index=True
    )
    url_resultado = Column(String(500), nullable=True)
    detalle_error = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), default=obtener_ahora_utc, nullable=False)
    finished_at = Column(DateTime(timezone=True), nullable=True)

    # Relaciones
    sitio = relationship("Sitio", back_populates="despliegues")
    publicacion = relationship("Publicacion", back_populates="despliegues")
    usuario_solicitante = relationship("Usuario")
