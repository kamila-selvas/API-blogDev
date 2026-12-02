"""
Servicio para la lógica de negocio de Sitios web.
"""
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.models.sitio import Sitio
from app.schemas.sitio import SitioCreate, SitioUpdate
from app.repositories.sitio_repository import SitioRepository


class SitioService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = SitioRepository(db)

    def crear_sitio(self, datos: SitioCreate) -> Sitio:
        slug_normalizado = datos.slug.strip().lower()
        if self.repo.obtener_por_slug(slug_normalizado):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"codigo": "SLUG_DUPLICADO", "mensaje": f"Ya existe un sitio con el slug '{slug_normalizado}'."}
            )

        nuevo_sitio = Sitio(
            nombre=datos.nombre.strip(),
            slug=slug_normalizado,
            url_destino=datos.url_destino.strip() if datos.url_destino else None,
            configuracion=datos.configuracion or {}
        )
        return self.repo.crear(nuevo_sitio)

    def obtener_sitio(self, sitio_id: int) -> Sitio:
        sitio = self.repo.obtener_por_id(sitio_id)
        if not sitio:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"codigo": "SITIO_NO_ENCONTRADO", "mensaje": f"No se encontró el sitio con ID {sitio_id}."}
            )
        return sitio

    def listar_sitios(self, skip: int = 0, limit: int = 100) -> List[Sitio]:
        return self.repo.listar(skip=skip, limit=limit)

    def actualizar_sitio(self, sitio_id: int, datos: SitioUpdate) -> Sitio:
        sitio = self.obtener_sitio(sitio_id)

        if datos.slug is not None:
            slug_normalizado = datos.slug.strip().lower()
            existente = self.repo.obtener_por_slug(slug_normalizado)
            if existente and existente.sitio_id != sitio_id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={"codigo": "SLUG_DUPLICADO", "mensaje": f"Ya existe otro sitio con el slug '{slug_normalizado}'."}
                )
            sitio.slug = slug_normalizado

        if datos.nombre is not None:
            sitio.nombre = datos.nombre.strip()

        if datos.url_destino is not None:
            sitio.url_destino = datos.url_destino.strip() if datos.url_destino else None

        if datos.configuracion is not None:
            sitio.configuracion = datos.configuracion

        return self.repo.actualizar(sitio)
