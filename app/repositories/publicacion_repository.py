"""
Repositorio para la entidad Publicacion.
Operaciones de base de datos para la gestión editorial y control de estados.
"""
from typing import Optional, List
from sqlalchemy.orm import Session
from app.models.publicacion import Publicacion, EstadoPublicacion


class PublicacionRepository:
    def __init__(self, db: Session):
        self.db = db

    def obtener_por_id(self, publicacion_id: int) -> Optional[Publicacion]:
        return self.db.query(Publicacion).filter(Publicacion.publicacion_id == publicacion_id).first()

    def obtener_por_sitio_y_slug(self, sitio_id: int, slug: str) -> Optional[Publicacion]:
        return (
            self.db.query(Publicacion)
            .filter(Publicacion.sitio_id == sitio_id, Publicacion.slug == slug.strip().lower())
            .first()
        )

    def listar(
        self,
        sitio_id: Optional[int] = None,
        estado: Optional[EstadoPublicacion] = None,
        categoria_id: Optional[int] = None,
        autor_id: Optional[int] = None,
        skip: int = 0,
        limit: int = 50
    ) -> List[Publicacion]:
        query = self.db.query(Publicacion)

        if sitio_id is not None:
            query = query.filter(Publicacion.sitio_id == sitio_id)
        if estado is not None:
            query = query.filter(Publicacion.estado == estado)
        if categoria_id is not None:
            query = query.filter(Publicacion.categoria_id == categoria_id)
        if autor_id is not None:
            query = query.filter(Publicacion.autor_id == autor_id)

        return query.order_by(Publicacion.updated_at.desc()).offset(skip).limit(limit).all()

    def crear(self, publicacion: Publicacion) -> Publicacion:
        self.db.add(publicacion)
        self.db.commit()
        self.db.refresh(publicacion)
        return publicacion

    def actualizar(self, publicacion: Publicacion) -> Publicacion:
        self.db.commit()
        self.db.refresh(publicacion)
        return publicacion

    def eliminar(self, publicacion: Publicacion) -> None:
        self.db.delete(publicacion)
        self.db.commit()
