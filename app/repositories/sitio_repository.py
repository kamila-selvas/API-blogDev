"""
Repositorio para la entidad Sitio.
Encapsula todas las operaciones de base de datos sobre sitios web.
"""
from typing import Optional, List
from sqlalchemy.orm import Session
from app.models.sitio import Sitio


class SitioRepository:
    def __init__(self, db: Session):
        self.db = db

    def obtener_por_id(self, sitio_id: int) -> Optional[Sitio]:
        return self.db.query(Sitio).filter(Sitio.sitio_id == sitio_id).first()

    def obtener_por_slug(self, slug: str) -> Optional[Sitio]:
        return self.db.query(Sitio).filter(Sitio.slug == slug.strip().lower()).first()

    def listar(self, skip: int = 0, limit: int = 100) -> List[Sitio]:
        return self.db.query(Sitio).offset(skip).limit(limit).all()

    def crear(self, sitio: Sitio) -> Sitio:
        self.db.add(sitio)
        self.db.commit()
        self.db.refresh(sitio)
        return sitio

    def actualizar(self, sitio: Sitio) -> Sitio:
        self.db.commit()
        self.db.refresh(sitio)
        return sitio
