"""
Controlador HTTP para Categorías.
Rutas para la gestión taxonómica de publicaciones por sitio.
"""
from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.dependencies import obtener_usuario_actual, requiere_administrador
from app.models.usuario import Usuario
from app.schemas.categoria import CategoriaCreate, CategoriaUpdate, CategoriaRead
from app.services.categoria_service import CategoriaService

router = APIRouter(tags=["Categorías"])


@router.post("/sitios/{sitio_id}/categorias", response_model=CategoriaRead, status_code=status.HTTP_201_CREATED)
def crear_categoria(
    sitio_id: int,
    datos: CategoriaCreate,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(requiere_administrador)
):
    """Crea una nueva categoría para un sitio específico (Solo Administrador)."""
    servicio = CategoriaService(db)
    return servicio.crear_categoria(sitio_id, datos)


@router.get("/sitios/{sitio_id}/categorias", response_model=List[CategoriaRead], status_code=status.HTTP_200_OK)
def listar_categorias(
    sitio_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(obtener_usuario_actual)
):
    """Lista todas las categorías de un sitio específico (Acceso autenticado)."""
    servicio = CategoriaService(db)
    return servicio.listar_categorias_por_sitio(sitio_id)


@router.patch("/categorias/{id}", response_model=CategoriaRead, status_code=status.HTTP_200_OK)
def actualizar_categoria(
    id: int,
    datos: CategoriaUpdate,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(requiere_administrador)
):
    """Actualiza una categoría (Solo Administrador). El sitio_id es inmutable."""
    servicio = CategoriaService(db)
    return servicio.actualizar_categoria(id, datos)


@router.delete("/categorias/{id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_categoria(
    id: int,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(requiere_administrador)
):
    """Elimina una categoría si no tiene publicaciones asociadas (Solo Administrador)."""
    servicio = CategoriaService(db)
    servicio.eliminar_categoria(id)
    return None
