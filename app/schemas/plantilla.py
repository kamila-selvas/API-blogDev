"""
Esquemas Pydantic para la entidad Plantilla.
Solo existe la plantilla «Estándar», accesible en modo solo lectura por API.
"""
from typing import Optional
from pydantic import BaseModel, ConfigDict


class PlantillaRead(BaseModel):
    plantilla_id: int
    nombre: str
    descripcion: Optional[str]

    model_config = ConfigDict(from_attributes=True)
