"""
Repositorio para la entidad Categoria.
Implementa consultas y validaciones de base de datos para la regla R1.
"""
from typing import Optional, List
from sqlalchemy import func
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.models.categoria import Categoria
from app.models.publicacion import Publicacion


class CategoriaRepository:
    def __init__(self, db: Session):
        self.db = db

    def obtener_por_id(self, categoria_id: int) -> Optional[Categoria]:
        return self.db.query(Categoria).filter(Categoria.categoria_id == categoria_id).first()

    def obtener_por_sitio_y_slug(self, sitio_id: int, slug: str) -> Optional[Categoria]:
        return (
            self.db.query(Categoria)
            .filter(Categoria.sitio_id == sitio_id, Categoria.slug == slug.strip().lower())
            .first()
        )

    def obtener_por_sitio_y_nombre(self, sitio_id: int, nombre: str) -> Optional[Categoria]:
        """
        Regla R1: Comprobación de unicidad de nombre dentro del sitio,
        sin distinguir mayúsculas/minúsculas ni espacios sobrantes.
        """
        nombre_normalizado = nombre.strip().lower()
        return (
            self.db.query(Categoria)
            .filter(
                Categoria.sitio_id == sitio_id,
                func.lower(func.trim(Categoria.nombre)) == nombre_normalizado
            )
            .first()
        )

    def listar_por_sitio(self, sitio_id: int) -> List[Categoria]:
        return (
            self.db.query(Categoria)
            .filter(Categoria.sitio_id == sitio_id)
            .order_by(Categoria.categoria_id.asc())
            .all()
        )

    def crear(self, categoria: Categoria) -> Categoria:
        try:
            self.db.add(categoria)
            self.db.commit()
            self.db.refresh(categoria)
            return categoria
        except IntegrityError as exc:
            self.db.rollback()
            raise exc

    def actualizar(self, categoria: Categoria) -> Categoria:
        try:
            self.db.commit()
            self.db.refresh(categoria)
            return categoria
        except IntegrityError as exc:
            self.db.rollback()
            raise exc

    def eliminar(self, categoria: Categoria) -> None:
        self.db.delete(categoria)
        self.db.commit()

    def contar_publicaciones(self, categoria_id: int) -> int:
        """
        Regla R1: Retorna el número de publicaciones asociadas a la categoría.
        """
        return self.db.query(Publicacion).filter(Publicacion.categoria_id == categoria_id).count()
