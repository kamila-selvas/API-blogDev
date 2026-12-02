"""
Esquemas Pydantic para la entidad Publicacion.
"""
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict
from app.models.publicacion import EstadoPublicacion
from app.schemas.sitio import SitioRead
from app.schemas.categoria import CategoriaRead
from app.schemas.plantilla import PlantillaRead


class PublicacionCreate(BaseModel):
    sitio_id: int = Field(..., description="ID del sitio al que pertenecerá la publicación (inmutable)")
    titulo: str = Field(..., min_length=1, max_length=255, description="Título de la publicación")
    slug: str = Field(..., min_length=1, max_length=255, description="Slug único dentro del sitio")
    categoria_id: Optional[int] = Field(None, description="Categoría asociada (opcional mientras sea borrador)")
    plantilla_id: Optional[int] = Field(None, description="Plantilla visual (si no se envía, se asigna 'Estándar')")
    contenido: Optional[str] = Field("", description="Contenido HTML del editor enriquecido")
    resumen: Optional[str] = Field(None, description="Resumen o extracto breve")
    imagen_url: Optional[str] = Field(None, max_length=500, description="URL de imagen destacada")


class PublicacionUpdate(BaseModel):
    titulo: Optional[str] = Field(None, min_length=1, max_length=255)
    slug: Optional[str] = Field(None, min_length=1, max_length=255)
    categoria_id: Optional[int] = None
    plantilla_id: Optional[int] = None
    contenido: Optional[str] = None
    resumen: Optional[str] = None
    imagen_url: Optional[str] = None
    # Nota R3: sitio_id y autor_id son estrictamente inmutables


class PublicacionRead(BaseModel):
    publicacion_id: int
    sitio_id: int
    categoria_id: Optional[int]
    plantilla_id: int
    autor_id: int
    titulo: str
    slug: str
    contenido: str
    resumen: Optional[str]
    imagen_url: Optional[str]
    estado: EstadoPublicacion
    created_at: datetime
    updated_at: datetime
    published_at: Optional[datetime]
    archived_at: Optional[datetime]
    despliegue_id: Optional[int] = Field(None, description="ID del despliegue generado (si la acción lo amerita)")

    model_config = ConfigDict(from_attributes=True)


class PublicacionPreviewResponse(BaseModel):
    publicacion: PublicacionRead
    sitio: SitioRead
    plantilla: PlantillaRead
    categoria: Optional[CategoriaRead] = None
    html_preview: str = Field(..., description="Estructura HTML combinada para previsualización privada")
