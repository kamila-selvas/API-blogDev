"""
Controlador para la gestión administrativa de usuarios.
Rutas protegidas con acceso exclusivo para el rol ADMINISTRADOR (Regla R2).
"""
from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import requiere_administrador
from app.models.usuario import Usuario
from app.schemas.usuario import UsuarioCreate, UsuarioUpdate, UsuarioRead
from app.services.usuario_service import UsuarioService

router = APIRouter(prefix="/usuarios", tags=["Usuarios (Administración)"])


@router.post("", response_model=UsuarioRead, status_code=status.HTTP_201_CREATED)
def crear_usuario(
    datos: UsuarioCreate,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(requiere_administrador)
):
    """Crea un nuevo usuario en el sistema (solo ADMINISTRADOR)."""
    return UsuarioService.crear_usuario(db, datos)


@router.get("", response_model=List[UsuarioRead], status_code=status.HTTP_200_OK)
def listar_usuarios(
    db: Session = Depends(get_db),
    admin: Usuario = Depends(requiere_administrador)
):
    """Lista todos los usuarios registrados (solo ADMINISTRADOR)."""
    return UsuarioService.listar_usuarios(db)


@router.get("/{id}", response_model=UsuarioRead, status_code=status.HTTP_200_OK)
def obtener_usuario(
    id: int,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(requiere_administrador)
):
    """Consulta los datos de un usuario por su ID (solo ADMINISTRADOR)."""
    return UsuarioService.obtener_por_id(db, id)


@router.patch("/{id}", response_model=UsuarioRead, status_code=status.HTTP_200_OK)
def actualizar_usuario(
    id: int,
    datos: UsuarioUpdate,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(requiere_administrador)
):
    """
    Actualiza datos de un usuario: nombre, rol, estado activo o contraseña.
    No existe DELETE físico de usuarios: la baja se realiza configurando activo=False.
    """
    return UsuarioService.actualizar_usuario(db, id, datos)
