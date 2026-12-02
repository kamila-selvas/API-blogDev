"""
Repositorio para la entidad Plantilla.
Permite consultas de solo lectura para la plantilla «Estándar».
"""
from typing import Optional, List
from sqlalchemy.orm import Session
from app.models.plantilla import Plantilla


class PlantillaRepository:
    def __init__(self, db: Session):
        self.db = db

    def obtener_por_id(self, plantilla_id: int) -> Optional[Plantilla]:
        return self.db.query(Plantilla).filter(Plantilla.plantilla_id == plantilla_id).first()

    def obtener_por_nombre(self, nombre: str) -> Optional[Plantilla]:
        return self.db.query(Plantilla).filter(Plantilla.nombre == nombre.strip()).first()

    def listar(self) -> List[Plantilla]:
        return self.db.query(Plantilla).order_by(Plantilla.plantilla_id.asc()).all()
