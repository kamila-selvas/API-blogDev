"""
Esquemas Pydantic para la entidad Despliegue.
"""
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict
from app.models.despliegue import MotivoDespliegue, EstadoDespliegue


class DespliegueRead(BaseModel):
    despliegue_id: int
    sitio_id: int
    publicacion_id: Optional[int] = None
    motivo: MotivoDespliegue
    solicitado_por: int
    estado: EstadoDespliegue
    url_resultado: Optional[str] = None
    detalle_error: Optional[str] = None
    created_at: datetime
    finished_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class DespliegueResultadoRequest(BaseModel):
    estado: EstadoDespliegue = Field(..., description="Resultado final: COMPLETADO o FALLIDO")
    url_resultado: Optional[str] = Field(None, description="URL pública generada tras el despliegue exitoso")
    detalle_error: Optional[str] = Field(None, description="Mensaje de error técnico en caso de fallo en API 2")
