"""
Entidad Plantilla.
Solo existe la plantilla «Estándar», accesible en modo solo lectura por API.
"""
from sqlalchemy import Column, Integer, String, Text
from sqlalchemy.orm import relationship
from app.core.database import Base


class Plantilla(Base):
    __tablename__ = "plantillas"

    plantilla_id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    nombre = Column(String(120), unique=True, nullable=False)
    descripcion = Column(Text, nullable=True)

    # Relaciones
    publicaciones = relationship("Publicacion", back_populates="plantilla")
