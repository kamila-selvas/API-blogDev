"""
Esquemas Pydantic para la entidad Sitio.
"""
from typing import Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class SitioBase(BaseModel):
    nombre: str = Field(..., min_length=1, max_length=120, description="Nombre legible del sitio web")
    slug: str = Field(..., min_length=1, max_length=120, description="Identificador amigable único del sitio (ej. blogdev, landing)")
    url_destino: Optional[str] = Field(None, max_length=255, description="URL pública de despliegue en Vercel u otro destino")
    configuracion: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Configuración adicional en JSON")


class SitioCreate(SitioBase):
    pass


class SitioUpdate(BaseModel):
    nombre: Optional[str] = Field(None, min_length=1, max_length=120)
    slug: Optional[str] = Field(None, min_length=1, max_length=120)
    url_destino: Optional[str] = Field(None, max_length=255)
    configuracion: Optional[Dict[str, Any]] = None


class SitioRead(BaseModel):
    sitio_id: int
    nombre: str
    slug: str
    url_destino: Optional[str]
    configuracion: Dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
