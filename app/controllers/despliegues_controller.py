"""
Controlador HTTP para Despliegues y callback de API 2.
"""
from typing import List
from fastapi import APIRouter, Depends, status, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.dependencies import requiere_administrador, verificar_service_key_header
from app.models.usuario import Usuario
from app.schemas.despliegue import DespliegueRead, DespliegueResultadoRequest
from app.services.despliegue_service import DespliegueService

router = APIRouter(tags=["Despliegues"])


@router.post("/sitios/{sitio_id}/despliegues", response_model=DespliegueRead, status_code=status.HTTP_202_ACCEPTED)
def solicitar_despliegue_manual(
    sitio_id: int,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(requiere_administrador)
):
    """Solicita un despliegue manual para el sitio web (Solo Administrador, 202 Accepted)."""
    servicio = DespliegueService(db)
    return servicio.solicitar_despliegue_manual(admin, sitio_id)


@router.get("/sitios/{sitio_id}/despliegues", response_model=List[DespliegueRead], status_code=status.HTTP_200_OK)
def listar_despliegues_sitio(
    sitio_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    admin: Usuario = Depends(requiere_administrador)
):
    """Lista el historial de despliegues de un sitio ordenado cronológicamente (Solo Administrador)."""
    servicio = DespliegueService(db)
    return servicio.listar_despliegues_por_sitio(sitio_id, skip=skip, limit=limit)


@router.get("/despliegues/{id}", response_model=DespliegueRead, status_code=status.HTTP_200_OK)
def obtener_despliegue(
    id: int,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(requiere_administrador)
):
    """Obtiene el detalle y estado de un despliegue específico (Solo Administrador)."""
    servicio = DespliegueService(db)
    return servicio.obtener_despliegue(id)


@router.post(
    "/despliegues/{id}/resultado",
    response_model=DespliegueRead,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verificar_service_key_header)]
)
def reportar_resultado_despliegue(
    id: int,
    datos: DespliegueResultadoRequest,
    db: Session = Depends(get_db)
):
    """
    Callback invocado por API 2 para reportar el resultado (COMPLETADO o FALLIDO).
    Requiere cabecera de autenticación 'X-Service-Key'.
    Maneja idempotencia y valida inconsistencias de estado (409).
    """
    servicio = DespliegueService(db)
    return servicio.procesar_resultado_callback(id, datos)
