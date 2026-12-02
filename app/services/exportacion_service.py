"""
Servicio para la exportación de contenidos hacia API 2 (Astro SSG).
Regla base 3: Solo las publicaciones PUBLICADAS aparecen en la exportación;
nunca los borradores ni las archivadas.
"""
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.models.publicacion import EstadoPublicacion
from app.schemas.exportacion import ExportacionSitioResponse
from app.schemas.sitio import SitioRead
from app.schemas.plantilla import PlantillaRead
from app.schemas.categoria import CategoriaRead
from app.schemas.publicacion import PublicacionRead
from app.repositories.sitio_repository import SitioRepository
from app.repositories.categoria_repository import CategoriaRepository
from app.repositories.plantilla_repository import PlantillaRepository
from app.repositories.publicacion_repository import PublicacionRepository


class ExportacionService:
    def __init__(self, db: Session):
        self.db = db
        self.sitio_repo = SitioRepository(db)
        self.categoria_repo = CategoriaRepository(db)
        self.plantilla_repo = PlantillaRepository(db)
        self.publicacion_repo = PublicacionRepository(db)

    def obtener_exportacion_sitio(self, sitio_id: int) -> ExportacionSitioResponse:
        sitio = self.sitio_repo.obtener_por_id(sitio_id)
        if not sitio:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"codigo": "SITIO_NO_ENCONTRADO", "mensaje": f"No se encontró el sitio con ID {sitio_id}."}
            )

        # Plantilla Estándar
        plantilla = self.plantilla_repo.obtener_por_nombre("Estándar")
        if not plantilla:
            plantillas = self.plantilla_repo.listar()
            plantilla = plantillas[0] if plantillas else None

        # Categorías del sitio
        categorias = self.categoria_repo.listar_por_sitio(sitio_id)

        # Regla 3: ÚNICAMENTE publicaciones en estado PUBLICADA
        publicaciones_publicadas = self.publicacion_repo.listar(
            sitio_id=sitio_id,
            estado=EstadoPublicacion.PUBLICADA,
            skip=0,
            limit=1000
        )

        return ExportacionSitioResponse(
            sitio=SitioRead.model_validate(sitio),
            plantilla=PlantillaRead.model_validate(plantilla),
            categorias=[CategoriaRead.model_validate(c) for c in categorias],
            publicaciones=[PublicacionRead.model_validate(p) for p in publicaciones_publicadas]
        )
