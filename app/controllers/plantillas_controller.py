"""
Controlador HTTP para Plantillas.
Rutas de solo lectura para la plantilla «Estándar».
"""
from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.dependencies import obtener_usuario_actual
from app.models.usuario import Usuario
from app.schemas.plantilla import PlantillaRead
from app.services.plantilla_service import PlantillaService

router = APIRouter(tags=["Plantillas"])


@router.get("/plantillas", response_model=List[PlantillaRead], status_code=status.HTTP_200_OK)
def listar_plantillas(
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(obtener_usuario_actual)
):
    """Lista las plantillas disponibles (Solo lectura, Acceso autenticado)."""
    servicio = PlantillaService(db)
    return servicio.listar_plantillas()


@router.get("/plantillas/{id}", response_model=PlantillaRead, status_code=status.HTTP_200_OK)
def obtener_plantilla(
    id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(obtener_usuario_actual)
):
    """Obtiene los detalles de una plantilla por su ID (Solo lectura, Acceso autenticado)."""
    servicio = PlantillaService(db)
    return servicio.obtener_plantilla(id)
