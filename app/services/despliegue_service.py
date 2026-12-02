"""
Servicio para la gestión de Despliegues y coordinación con API 2.
Maneja:
- Solicitud de despliegues manuales (202 Accepted).
- Notificación a API 2.
- Callback de resultado con idempotencia y control de transiciones contradictorias (409).
- Regla 11: Si la API 2 falla, la publicación no se revierte; el despliegue queda FALLIDO.
"""
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.models.usuario import Usuario
from app.models.despliegue import Despliegue, MotivoDespliegue, EstadoDespliegue
from app.models.base import obtener_ahora_utc
from app.schemas.despliegue import DespliegueResultadoRequest
from app.repositories.despliegue_repository import DespliegueRepository
from app.repositories.sitio_repository import SitioRepository
from app.integrations.api2_client import API2Client


class DespliegueService:
    def __init__(self, db: Session, api2_client: Optional[API2Client] = None):
        self.db = db
        self.repo = DespliegueRepository(db)
        self.sitio_repo = SitioRepository(db)
        self.api2_client = api2_client or API2Client()

    def _verificar_sitio_existe(self, sitio_id: int):
        sitio = self.sitio_repo.obtener_por_id(sitio_id)
        if not sitio:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"codigo": "SITIO_NO_ENCONTRADO", "mensaje": f"No se encontró el sitio con ID {sitio_id}."}
            )
        return sitio

    def solicitar_despliegue_manual(self, admin: Usuario, sitio_id: int) -> Despliegue:
        self._verificar_sitio_existe(sitio_id)

        # Crear registro de Despliegue en base de datos
        nuevo_despliegue = Despliegue(
            sitio_id=sitio_id,
            motivo=MotivoDespliegue.MANUAL,
            solicitado_por=admin.usuario_id,
            estado=EstadoDespliegue.SOLICITADO
        )
        despliegue = self.repo.crear(nuevo_despliegue)

        # Enviar petición a API 2
        exito, error_msg = self.api2_client.solicitar_generacion(
            despliegue_id=despliegue.despliegue_id,
            sitio_id=sitio_id,
            motivo="MANUAL"
        )

        # Regla 11: Si la API 2 falla al conectarse, registrar el error técnico en el despliegue
        if not exito:
            despliegue.estado = EstadoDespliegue.FALLIDO
            despliegue.detalle_error = error_msg
            despliegue.finished_at = obtener_ahora_utc()
            self.repo.actualizar(despliegue)

        return despliegue

    def listar_despliegues_por_sitio(self, sitio_id: int, skip: int = 0, limit: int = 50) -> List[Despliegue]:
        self._verificar_sitio_existe(sitio_id)
        return self.repo.listar_por_sitio(sitio_id=sitio_id, skip=skip, limit=limit)

    def obtener_despliegue(self, despliegue_id: int) -> Despliegue:
        despliegue = self.repo.obtener_por_id(despliegue_id)
        if not despliegue:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"codigo": "DESPLIEGUE_NO_ENCONTRADO", "mensaje": f"No se encontró el despliegue con ID {despliegue_id}."}
            )
        return despliegue

    def procesar_resultado_callback(
        self,
        despliegue_id: int,
        datos: DespliegueResultadoRequest
    ) -> Despliegue:
        despliegue = self.obtener_despliegue(despliegue_id)

        # Manejo de Idempotencia: si el estado entrante coincide con el actual, retornar sin error
        if despliegue.estado == datos.estado:
            if datos.url_resultado:
                despliegue.url_resultado = datos.url_resultado.strip()
            if datos.detalle_error:
                despliegue.detalle_error = datos.detalle_error.strip()
            return self.repo.actualizar(despliegue)

        # Detección de contradicción: no se puede alterar un resultado ya finalizado
        if despliegue.estado in (EstadoDespliegue.COMPLETADO, EstadoDespliegue.FALLIDO):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "codigo": "CONFLICTO",
                    "mensaje": f"El despliegue ya se encuentra finalizado en estado '{despliegue.estado.value}' y no admite cambios contradictorios."
                }
            )

        # Transición hacia estado final
        despliegue.estado = datos.estado
        despliegue.finished_at = obtener_ahora_utc()
        if datos.url_resultado:
            despliegue.url_resultado = datos.url_resultado.strip()
        if datos.detalle_error:
            despliegue.detalle_error = datos.detalle_error.strip()

        # Si el despliegue fue exitoso y reporta una URL de destino, actualizar el sitio si no tenía una
        if datos.estado == EstadoDespliegue.COMPLETADO and datos.url_resultado:
            sitio = self.sitio_repo.obtener_por_id(despliegue.sitio_id)
            if sitio and not sitio.url_destino:
                sitio.url_destino = datos.url_resultado.strip()
                self.sitio_repo.actualizar(sitio)

        return self.repo.actualizar(despliegue)
