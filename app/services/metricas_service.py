"""
Servicio para la integración de métricas (API 3).
Regla 8: Las métricas corresponden al sitio seleccionado y no se inventan:
si no hay datos reales, devuelve valores nulos con un mensaje claro, nunca números falsos.
"""
from typing import Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.schemas.metricas import MetricasResponse, DatosMetricas
from app.repositories.sitio_repository import SitioRepository
from app.integrations.api3_client import API3Client


class MetricasService:
    def __init__(self, db: Session, api3_client: Optional[API3Client] = None):
        self.db = db
        self.sitio_repo = SitioRepository(db)
        self.api3_client = api3_client or API3Client()

    def obtener_metricas_sitio(
        self,
        sitio_id: int,
        fecha_inicio: Optional[str] = None,
        fecha_fin: Optional[str] = None
    ) -> MetricasResponse:
        sitio = self.sitio_repo.obtener_por_id(sitio_id)
        if not sitio:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"codigo": "SITIO_NO_ENCONTRADO", "mensaje": f"No se encontró el sitio con ID {sitio_id}."}
            )

        disponible, mensaje, datos = self.api3_client.consultar_metricas(
            sitio_id=sitio_id,
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin
        )

        datos_schema = None
        if datos:
            datos_schema = DatosMetricas(**datos)

        return MetricasResponse(
            sitio_id=sitio_id,
            disponible=disponible,
            mensaje=mensaje,
            datos=datos_schema
        )
