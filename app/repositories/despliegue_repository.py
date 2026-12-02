"""
Repositorio para la entidad Despliegue.
"""
from typing import Optional, List
from sqlalchemy.orm import Session
from app.models.despliegue import Despliegue


class DespliegueRepository:
    def __init__(self, db: Session):
        self.db = db

    def obtener_por_id(self, despliegue_id: int) -> Optional[Despliegue]:
        return self.db.query(Despliegue).filter(Despliegue.despliegue_id == despliegue_id).first()

    def listar_por_sitio(self, sitio_id: int, skip: int = 0, limit: int = 50) -> List[Despliegue]:
        return (
            self.db.query(Despliegue)
            .filter(Despliegue.sitio_id == sitio_id)
            .order_by(Despliegue.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    def crear(self, despliegue: Despliegue) -> Despliegue:
        self.db.add(despliegue)
        self.db.commit()
        self.db.refresh(despliegue)
        return despliegue

    def actualizar(self, despliegue: Despliegue) -> Despliegue:
        self.db.commit()
        self.db.refresh(despliegue)
        return despliegue
