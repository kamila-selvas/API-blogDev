"""
Controlador HTTP para Sitios Web.
Rutas administrativas y de consulta para la gestión de sitios (BlogDev, Landing profesional).
"""
from typing import List
from fastapi import APIRouter, Depends, status, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.dependencies import obtener_usuario_actual, requiere_administrador
from app.models.usuario import Usuario
from app.schemas.sitio import SitioCreate, SitioUpdate, SitioRead
from app.services.sitio_service import SitioService

router = APIRouter(tags=["Sitios"])


@router.post("/sitios", response_model=SitioRead, status_code=status.HTTP_201_CREATED)
def crear_sitio(
    datos: SitioCreate,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(requiere_administrador)
):
    """Crea un nuevo sitio web en el CMS (Solo Administrador)."""
    servicio = SitioService(db)
    return servicio.crear_sitio(datos)


@router.get("/sitios", response_model=List[SitioRead], status_code=status.HTTP_200_OK)
def listar_sitios(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(obtener_usuario_actual)
):
    """Lista todos los sitios web registrados (Acceso autenticado)."""
    servicio = SitioService(db)
    return servicio.listar_sitios(skip=skip, limit=limit)


@router.get("/sitios/{id}", response_model=SitioRead, status_code=status.HTTP_200_OK)
def obtener_sitio(
    id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(obtener_usuario_actual)
):
    """Obtiene los detalles de un sitio web por su ID (Acceso autenticado)."""
    servicio = SitioService(db)
    return servicio.obtener_sitio(id)


@router.patch("/sitios/{id}", response_model=SitioRead, status_code=status.HTTP_200_OK)
def actualizar_sitio(
    id: int,
    datos: SitioUpdate,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(requiere_administrador)
):
    """Actualiza metadatos de un sitio web (Solo Administrador)."""
    servicio = SitioService(db)
    return servicio.actualizar_sitio(id, datos)
