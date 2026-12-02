"""
Controlador HTTP para Publicaciones.
Gestiona el ciclo de vida editorial completo:
- Creación de borradores
- Listado y detalle con aislamiento por rol (R2)
- Edición con verificación de estados (R3)
- Publicación con validación de invariantes (Regla 9)
- Archivado terminal (R3)
- Eliminación restringida a borradores nunca publicados (R3)
- Previsualización privada protegida (Regla 4)
"""
from typing import List, Optional
from fastapi import APIRouter, Depends, status, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.dependencies import obtener_usuario_actual, requiere_administrador
from app.models.usuario import Usuario
from app.models.publicacion import EstadoPublicacion
from app.schemas.publicacion import (
    PublicacionCreate,
    PublicacionUpdate,
    PublicacionRead,
    PublicacionPreviewResponse
)
from app.services.publicacion_service import PublicacionService

router = APIRouter(tags=["Publicaciones"])


@router.post("/publicaciones", response_model=PublicacionRead, status_code=status.HTTP_201_CREATED)
def crear_publicacion(
    datos: PublicacionCreate,
    db: Session = Depends(get_db),
    usuario_actual: Usuario = Depends(obtener_usuario_actual)
):
    """Crea una nueva publicación en estado BORRADOR (USUARIO o ADMINISTRADOR)."""
    servicio = PublicacionService(db)
    return servicio.crear_publicacion(usuario_actual, datos)


@router.get("/publicaciones", response_model=List[PublicacionRead], status_code=status.HTTP_200_OK)
def listar_publicaciones(
    sitio_id: Optional[int] = Query(None, description="Filtrar por ID del sitio"),
    estado: Optional[EstadoPublicacion] = Query(None, description="Filtrar por estado editorial"),
    categoria_id: Optional[int] = Query(None, description="Filtrar por ID de categoría"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    usuario_actual: Usuario = Depends(obtener_usuario_actual)
):
    """
    Lista publicaciones con filtros.
    Regla R2: Un usuario estándar solo recibe sus propios borradores;
    solicitar publicaciones publicadas o archivadas devuelve 403.
    """
    servicio = PublicacionService(db)
    return servicio.listar_publicaciones(
        usuario_actual=usuario_actual,
        sitio_id=sitio_id,
        estado=estado,
        categoria_id=categoria_id,
        skip=skip,
        limit=limit
    )


@router.get("/publicaciones/{id}", response_model=PublicacionRead, status_code=status.HTTP_200_OK)
def obtener_publicacion(
    id: int,
    db: Session = Depends(get_db),
    usuario_actual: Usuario = Depends(obtener_usuario_actual)
):
    """
    Obtiene el detalle de una publicación.
    Regla R2: Un usuario estándar solo puede consultar sus propios borradores;
    si consulta una publicación ajena o publicada/archivada, recibe 404 NO_ENCONTRADO.
    """
    servicio = PublicacionService(db)
    return servicio.obtener_publicacion(usuario_actual, id)


@router.patch("/publicaciones/{id}", response_model=PublicacionRead, status_code=status.HTTP_200_OK)
def actualizar_publicacion(
    id: int,
    datos: PublicacionUpdate,
    db: Session = Depends(get_db),
    usuario_actual: Usuario = Depends(obtener_usuario_actual)
):
    """
    Actualiza el contenido de una publicación.
    Regla R3:
    - sitio_id y autor_id son inmutables.
    - ARCHIVADA devuelve 409 (estado terminal).
    - Editar una PUBLICADA genera automáticamente un Despliegue (motivo EDICION).
    """
    servicio = PublicacionService(db)
    return servicio.actualizar_publicacion(usuario_actual, id, datos)


@router.post("/publicaciones/{id}/publicar", response_model=PublicacionRead, status_code=status.HTTP_200_OK)
def publicar_publicacion(
    id: int,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(requiere_administrador)
):
    """
    Promueve un borrador a PUBLICADA (Solo Administrador).
    Regla 9: Valida invariantes completas; si faltan campos obligatorios devuelve 422.
    Regla R3: Genera automáticamente un Despliegue (motivo PUBLICACION).
    """
    servicio = PublicacionService(db)
    return servicio.publicar_publicacion(admin, id)


@router.post("/publicaciones/{id}/archivar", response_model=PublicacionRead, status_code=status.HTTP_200_OK)
def archivar_publicacion(
    id: int,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(requiere_administrador)
):
    """
    Archiva una publicación previamente publicada (Solo Administrador).
    Regla R3: Transición terminal; genera automáticamente un Despliegue (motivo ARCHIVADO).
    """
    servicio = PublicacionService(db)
    return servicio.archivar_publicacion(admin, id)


@router.delete("/publicaciones/{id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_publicacion(
    id: int,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(requiere_administrador)
):
    """
    Elimina físicamente un borrador que NUNCA haya sido publicado (Solo Administrador).
    Regla R3: Si la publicación fue publicada o está archivada, devuelve 409.
    """
    servicio = PublicacionService(db)
    servicio.eliminar_publicacion(admin, id)
    return None


@router.get("/publicaciones/{id}/previsualizacion", response_model=PublicacionPreviewResponse, status_code=status.HTTP_200_OK)
def previsualizar_publicacion(
    id: int,
    db: Session = Depends(get_db),
    usuario_actual: Usuario = Depends(obtener_usuario_actual)
):
    """
    Previsualización privada del contenido (Regla 4: Requiere autenticación).
    Regla R2: Los usuarios estándar solo pueden previsualizar sus propios borradores.
    """
    servicio = PublicacionService(db)
    return servicio.previsualizar_publicacion(usuario_actual, id)
