"""
Servicio para la consulta de Plantillas.
Solo existe la plantilla «Estándar», accesible en modo solo lectura por API.
"""
from typing import List
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.models.plantilla import Plantilla
from app.repositories.plantilla_repository import PlantillaRepository


class PlantillaService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = PlantillaRepository(db)

    def listar_plantillas(self) -> List[Plantilla]:
        return self.repo.listar()

    def obtener_plantilla(self, plantilla_id: int) -> Plantilla:
        plantilla = self.repo.obtener_por_id(plantilla_id)
        if not plantilla:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"codigo": "PLANTILLA_NO_ENCONTRADA", "mensaje": f"No se encontró la plantilla con ID {plantilla_id}."}
            )
        return plantilla
