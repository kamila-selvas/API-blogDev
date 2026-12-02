"""
Dependencias de seguridad y autorización para FastAPI.
Implementa:
- R4: Validación de tokens JWT contra la lista de revocación y expiración.
- R2: Verificación de roles en backend leyendo el estado de la BD en cada petición.
- Verificación de clave de servicio X-Service-Key.
"""
from typing import Optional, Callable
from datetime import datetime, timezone
from fastapi import Depends, HTTPException, status, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decodificar_token, verificar_service_key
from app.models.usuario import Usuario, RolUsuario
from app.models.token_revocado import TokenRevocado

bearer_scheme = HTTPBearer(auto_error=False)


def obtener_token_raw(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme)
) -> str:
    """Extrae el token Bearer del header Authorization."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"codigo": "NO_AUTENTICADO", "mensaje": "Se requiere cabecera Authorization con token Bearer.", "detalles": []}
        )
    return credentials.credentials


def obtener_token_payload(
    token: str = Depends(obtener_token_raw),
    db: Session = Depends(get_db)
) -> dict:
    """
    Decodifica el token JWT y valida que no esté en la lista de revocación (R4)
    ni haya expirado.
    """
    try:
        payload = decodificar_token(token)
    except ValueError as e:
        error_code = str(e)
        if error_code == "TOKEN_EXPIRADO":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"codigo": "TOKEN_EXPIRADO", "mensaje": "El token de acceso ha expirado.", "detalles": []}
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"codigo": "NO_AUTENTICADO", "mensaje": "Token de acceso inválido.", "detalles": []}
        )

    jti = payload.get("jti")
    if not jti:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"codigo": "NO_AUTENTICADO", "mensaje": "Token sin identificador único jti.", "detalles": []}
        )

    # Verificar si el jti está en la lista de revocación
    revocado = db.query(TokenRevocado).filter(TokenRevocado.jti == jti).first()
    if revocado:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"codigo": "TOKEN_REVOCADO", "mensaje": "El token de acceso ha sido revocado tras cerrar sesión.", "detalles": []}
        )

    return payload


def obtener_usuario_actual(
    payload: dict = Depends(obtener_token_payload),
    db: Session = Depends(get_db)
) -> Usuario:
    """
    Regla R2: Lee al usuario y su rol directamente de la base de datos en CADA petición.
    Un cambio de rol o una desactivación surte efecto de inmediato.
    """
    usuario_id_str = payload.get("sub")
    if not usuario_id_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"codigo": "NO_AUTENTICADO", "mensaje": "Sujeto de token ausente.", "detalles": []}
        )

    try:
        usuario_id = int(usuario_id_str)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"codigo": "NO_AUTENTICADO", "mensaje": "Identificador de usuario inválido en token.", "detalles": []}
        )

    usuario = db.query(Usuario).filter(Usuario.usuario_id == usuario_id).first()
    if not usuario:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"codigo": "NO_AUTENTICADO", "mensaje": "El usuario asociado al token ya no existe.", "detalles": []}
        )

    if not usuario.activo:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"codigo": "NO_AUTENTICADO", "mensaje": "La cuenta de usuario está desactivada.", "detalles": []}
        )

    return usuario


def requiere_rol(*roles_permitidos: RolUsuario) -> Callable:
    """
    Fábrica de dependencias reutilizable para validar roles en el backend (R2).
    Si el rol del usuario no está en la lista de roles permitidos, responde 403 SIN_PERMISO.
    """
    def _verificar_rol(usuario: Usuario = Depends(obtener_usuario_actual)) -> Usuario:
        if usuario.rol not in roles_permitidos:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"codigo": "SIN_PERMISO", "mensaje": "No posee permisos suficientes para ejecutar esta acción.", "detalles": []}
            )
        return usuario
    return _verificar_rol


# Atajo para operaciones que exigen rol ADMINISTRADOR
requiere_administrador = requiere_rol(RolUsuario.ADMINISTRADOR)


def verificar_service_key_header(
    x_service_key: Optional[str] = Header(None, alias="X-Service-Key")
) -> None:
    """Valida el encabezado X-Service-Key para endpoints de integración de servicios."""
    if not verificar_service_key(x_service_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"codigo": "NO_AUTENTICADO", "mensaje": "Cabecera X-Service-Key inválida o ausente.", "detalles": []}
        )
