"""
Servicio para la administración de usuarios del CMS.
Operaciones reservadas exclusivamente para el rol ADMINISTRADOR.
"""
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.usuario import Usuario
from app.schemas.usuario import UsuarioCreate, UsuarioUpdate
from app.core.security import hashear_password


class UsuarioService:
    @staticmethod
    def crear_usuario(db: Session, datos: UsuarioCreate) -> Usuario:
        """Crea un nuevo usuario asegurando que el email sea único."""
        email_normalizado = datos.email.strip().lower()
        existente = db.query(Usuario).filter(Usuario.email == email_normalizado).first()
        if existente:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "codigo": "EMAIL_DUPLICADO",
                    "mensaje": f"El correo electrónico '{datos.email}' ya se encuentra registrado.",
                    "detalles": ["email"]
                }
            )

        nuevo_usuario = Usuario(
            email=email_normalizado,
            nombre=datos.nombre.strip(),
            password_hash=hashear_password(datos.password),
            rol=datos.rol,
            activo=datos.activo
        )
        db.add(nuevo_usuario)
        db.commit()
        db.refresh(nuevo_usuario)
        return nuevo_usuario

    @staticmethod
    def listar_usuarios(db: Session) -> List[Usuario]:
        """Obtiene el listado completo de usuarios registrados."""
        return db.query(Usuario).order_by(Usuario.usuario_id.asc()).all()

    @staticmethod
    def obtener_por_id(db: Session, usuario_id: int) -> Usuario:
        """Recupera un usuario específico por su ID."""
        usuario = db.query(Usuario).filter(Usuario.usuario_id == usuario_id).first()
        if not usuario:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "codigo": "USUARIO_NO_ENCONTRADO",
                    "mensaje": f"No se encontró ningún usuario con el ID #{usuario_id}.",
                    "detalles": [f"usuario_id={usuario_id}"]
                }
            )
        return usuario

    @staticmethod
    def actualizar_usuario(db: Session, usuario_id: int, datos: UsuarioUpdate) -> Usuario:
        """
        Actualiza los datos de un usuario (nombre, rol, activo, contraseña).
        Regla: No existe DELETE físico de usuarios; se gestiona su baja mediante activo=False.
        """
        usuario = UsuarioService.obtener_por_id(db, usuario_id)

        if datos.nombre is not None:
            usuario.nombre = datos.nombre.strip()
        if datos.rol is not None:
            usuario.rol = datos.rol
        if datos.activo is not None:
            usuario.activo = datos.activo
        if datos.password is not None:
            usuario.password_hash = hashear_password(datos.password)

        db.commit()
        db.refresh(usuario)
        return usuario
