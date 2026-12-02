"""
Controlador HTTP para la Exportación de Contenidos a API 2.
"""
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.dependencies import verificar_service_key_header
from app.schemas.exportacion import ExportacionSitioResponse
from app.services.exportacion_service import ExportacionService

router = APIRouter(tags=["Exportación"])


@router.get(
    "/exportacion/sitios/{sitio_id}",
    response_model=ExportacionSitioResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verificar_service_key_header)]
)
def exportar_contenido_sitio(
    sitio_id: int,
    db: Session = Depends(get_db)
):
    """
    Exporta todo el contenido publicado de un sitio web para que API 2 lo compile con Astro.
    Requiere cabecera de autenticación inter-servicios 'X-Service-Key'.
    Regla 3: Exporta ÚNICAMENTE las publicaciones en estado PUBLICADA.
    """
    servicio = ExportacionService(db)
    return servicio.obtener_exportacion_sitio(sitio_id)
