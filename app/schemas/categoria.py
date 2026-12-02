"""
Esquemas Pydantic para la entidad Categoria.
Regla R1: Cada categoría pertenece a un sitio específico y no puede cambiar de sitio.
"""
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class CategoriaBase(BaseModel):
    nombre: str = Field(..., min_length=1, max_length=120, description="Nombre de la categoría")
    slug: str = Field(..., min_length=1, max_length=120, description="Slug único dentro del sitio")


class CategoriaCreate(CategoriaBase):
    pass


class CategoriaUpdate(BaseModel):
    nombre: Optional[str] = Field(None, min_length=1, max_length=120)
    slug: Optional[str] = Field(None, min_length=1, max_length=120)
    # Nota R1: sitio_id es estrictamente inmutable y no se incluye en la actualización


class CategoriaRead(BaseModel):
    categoria_id: int
    sitio_id: int
    nombre: str
    slug: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
