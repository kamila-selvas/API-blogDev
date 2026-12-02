"""
Entidad TokenRevocado para la lista de revocación de sesiones JWT (Regla R4).
"""
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Index
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.models.base import obtener_ahora_utc


class TokenRevocado(Base):
    __tablename__ = "tokens_revocados"

    jti = Column(String(64), primary_key=True)  # Identificador único de JWT
    usuario_id = Column(Integer, ForeignKey("usuarios.usuario_id", ondelete="CASCADE"), nullable=False)
    revocado_en = Column(DateTime(timezone=True), default=obtener_ahora_utc, nullable=False)
    expira_en = Column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("ix_tokens_revocados_expira_en", "expira_en"),
    )

    # Relación
    usuario = relationship("Usuario", back_populates="tokens_revocados")
