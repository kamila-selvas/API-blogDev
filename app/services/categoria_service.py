"""
Servicio para la lógica de negocio de Categorías.
Implementa rigurosamente las reglas de diseño R1:
- Cada categoría pertenece a un sitio y no puede cambiar de sitio.
- Unicidad de nombre por sitio (sin distinguir mayúsculas/minúsculas ni espacios sobrantes).
- Unicidad de slug por sitio.
- Prohibición de eliminación si tiene publicaciones asociadas.
"""
from typing import List
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.models.categoria import Categoria
from app.schemas.categoria import CategoriaCreate, CategoriaUpdate
from app.repositories.categoria_repository import CategoriaRepository
from app.repositories.sitio_repository import SitioRepository


class CategoriaService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CategoriaRepository(db)
        self.sitio_repo = SitioRepository(db)

    def _verificar_sitio_existe(self, sitio_id: int):
        sitio = self.sitio_repo.obtener_por_id(sitio_id)
        if not sitio:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"codigo": "SITIO_NO_ENCONTRADO", "mensaje": f"No se encontró el sitio con ID {sitio_id}."}
            )
        return sitio

    def crear_categoria(self, sitio_id: int, datos: CategoriaCreate) -> Categoria:
        self._verificar_sitio_existe(sitio_id)

        nombre_limpio = datos.nombre.strip()
        slug_limpio = datos.slug.strip().lower()

        # Regla R1: Nombre único por sitio (sin distinguir mayúsculas ni espacios sobrantes)
        existente_nombre = self.repo.obtener_por_sitio_y_nombre(sitio_id, nombre_limpio)
        if existente_nombre:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "codigo": "CATEGORIA_NOMBRE_DUPLICADO",
                    "mensaje": f"Ya existe una categoría con el nombre '{nombre_limpio}' en este sitio."
                }
            )

        # Regla R1: Slug único por sitio
        existente_slug = self.repo.obtener_por_sitio_y_slug(sitio_id, slug_limpio)
        if existente_slug:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "codigo": "CATEGORIA_SLUG_DUPLICADO",
                    "mensaje": f"Ya existe una categoría con el slug '{slug_limpio}' en este sitio."
                }
            )

        nueva_categoria = Categoria(
            sitio_id=sitio_id,
            nombre=nombre_limpio,
            slug=slug_limpio
        )
        try:
            return self.repo.crear(nueva_categoria)
        except IntegrityError:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "codigo": "CATEGORIA_NOMBRE_DUPLICADO",
                    "mensaje": f"Ya existe una categoría con ese nombre o slug en este sitio (restricción en base de datos)."
                }
            )

    def listar_categorias_por_sitio(self, sitio_id: int) -> List[Categoria]:
        self._verificar_sitio_existe(sitio_id)
        return self.repo.listar_por_sitio(sitio_id)

    def obtener_categoria(self, categoria_id: int) -> Categoria:
        categoria = self.repo.obtener_por_id(categoria_id)
        if not categoria:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"codigo": "CATEGORIA_NO_ENCONTRADA", "mensaje": f"No se encontró la categoría con ID {categoria_id}."}
            )
        return categoria

    def actualizar_categoria(self, categoria_id: int, datos: CategoriaUpdate) -> Categoria:
        categoria = self.obtener_categoria(categoria_id)

        if datos.nombre is not None:
            nombre_limpio = datos.nombre.strip()
            existente_nombre = self.repo.obtener_por_sitio_y_nombre(categoria.sitio_id, nombre_limpio)
            if existente_nombre and existente_nombre.categoria_id != categoria_id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={
                        "codigo": "CATEGORIA_NOMBRE_DUPLICADO",
                        "mensaje": f"Ya existe otra categoría con el nombre '{nombre_limpio}' en este sitio."
                    }
                )
            categoria.nombre = nombre_limpio

        if datos.slug is not None:
            slug_limpio = datos.slug.strip().lower()
            existente_slug = self.repo.obtener_por_sitio_y_slug(categoria.sitio_id, slug_limpio)
            if existente_slug and existente_slug.categoria_id != categoria_id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={
                        "codigo": "CATEGORIA_SLUG_DUPLICADO",
                        "mensaje": f"Ya existe otra categoría con el slug '{slug_limpio}' en este sitio."
                    }
                )
            categoria.slug = slug_limpio

        # Regla R1: sitio_id es estrictamente inmutable (nunca cambia de sitio)
        try:
            return self.repo.actualizar(categoria)
        except IntegrityError:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "codigo": "CATEGORIA_NOMBRE_DUPLICADO",
                    "mensaje": "Ya existe otra categoría con ese nombre o slug en este sitio (restricción en base de datos)."
                }
            )

    def eliminar_categoria(self, categoria_id: int) -> None:
        categoria = self.obtener_categoria(categoria_id)

        # Regla R1: Una categoría con publicaciones no se puede eliminar
        conteo_publicaciones = self.repo.contar_publicaciones(categoria_id)
        if conteo_publicaciones > 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "codigo": "CATEGORIA_CON_PUBLICACIONES",
                    "mensaje": "No se puede eliminar la categoría porque tiene publicaciones asociadas."
                }
            )

        self.repo.eliminar(categoria)
