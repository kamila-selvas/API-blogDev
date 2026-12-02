"""
Controlador HTTP para Métricas y Analítica (API 3).
"""
from typing import Optional
from fastapi import APIRouter, Depends, status, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.dependencies import requiere_administrador
from app.models.usuario import Usuario
from app.schemas.metricas import MetricasResponse
from app.services.metricas_service import MetricasService

router = APIRouter(tags=["Métricas"])


@router.get("/sitios/{sitio_id}/metricas", response_model=MetricasResponse, status_code=status.HTTP_200_OK)
def consultar_metricas_sitio(
    sitio_id: int,
    fecha_inicio: Optional[str] = Query(None, description="Fecha inicio en formato YYYY-MM-DD"),
    fecha_fin: Optional[str] = Query(None, description="Fecha fin en formato YYYY-MM-DD"),
    db: Session = Depends(get_db),
    admin: Usuario = Depends(requiere_administrador)
):
    """
    Consulta métricas analíticas del sitio a API 3 vía GraphQL (Solo Administrador).
    Regla 8: Las métricas no se inventan; si no hay datos reales, devuelve valores nulos.
    """
    servicio = MetricasService(db)
    return servicio.obtener_metricas_sitio(sitio_id, fecha_inicio=fecha_inicio, fecha_fin=fecha_fin)
