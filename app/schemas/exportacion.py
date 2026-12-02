"""
Esquemas Pydantic para el endpoint de Exportación hacia API 2.
"""
from typing import List
from pydantic import BaseModel
from app.schemas.sitio import SitioRead
from app.schemas.plantilla import PlantillaRead
from app.schemas.categoria import CategoriaRead
from app.schemas.publicacion import PublicacionRead


class ExportacionSitioResponse(BaseModel):
    sitio: SitioRead
    plantilla: PlantillaRead
    categorias: List[CategoriaRead]
    publicaciones: List[PublicacionRead]  # Regla 3: ÚNICAMENTE publicaciones en estado PUBLICADA
