"""
Controlador de autenticación y sesión (Auth).
Rutas:
- POST /auth/login (público)
- POST /auth/logout (revoca token actual, responde 204)
- GET /auth/me (usuario autenticado)
"""
from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import obtener_usuario_actual, obtener_token_raw
from app.models.usuario import Usuario
from app.schemas.auth import LoginRequest, TokenResponse
from app.schemas.usuario import UsuarioRead
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Autenticación y Sesión"])


@router.post("/login", response_model=TokenResponse, status_code=status.HTTP_200_OK)
def login(
    credenciales: LoginRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    """
    Inicia sesión en el CMS.
    Aplica mensaje genérico ante credenciales incorrectas para evitar enumeración de usuarios
    y cuenta con limitación de intentos fallidos en memoria.
    """
    ip_cliente = request.client.host if request.client else "127.0.0.1"
    return AuthService.login(db, credenciales, ip_cliente=ip_cliente)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    token: str = Depends(obtener_token_raw),
    db: Session = Depends(get_db)
):
    """
    Cierra la sesión del usuario revocando el token JWT (Regla R4).
    Inserta el jti en la lista de revocación en base de datos.
    Si el token ya fue revocado, responde 401 TOKEN_REVOCADO.
    """
    AuthService.logout(db, token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=UsuarioRead, status_code=status.HTTP_200_OK)
def me(
    usuario_actual: Usuario = Depends(obtener_usuario_actual)
):
    """
    Devuelve los datos del usuario autenticado, incluyendo su rol.
    El rol y estado se verifican directamente en la base de datos en cada petición (R2).
    """
    return usuario_actual
