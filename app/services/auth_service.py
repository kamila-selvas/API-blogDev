"""
Servicio de autenticación y gestión de sesiones (Regla R4).
Incluye rate-limiting básico en memoria, emisión de JWT y revocación con purga.
"""
from datetime import datetime, timezone
from typing import Dict, Any, Tuple
import logging
from collections import defaultdict
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import verificar_password, crear_token_acceso, decodificar_token
from app.models.usuario import Usuario
from app.models.token_revocado import TokenRevocado
from app.schemas.auth import LoginRequest, TokenResponse

logger = logging.getLogger("cms_core.auth")

# Almacén en memoria simple para limitación de intentos de login
# Estructura: clave (ip o email) -> lista de timestamps de intentos fallidos
_intentos_fallidos: Dict[str, list] = defaultdict(list)
MAX_INTENTOS = 5
VENTANA_SEGUNDOS = 300  # 5 minutos


def _verificar_rate_limit(identificador: str) -> None:
    """Valida que no se excedan los intentos permitidos en la ventana de tiempo."""
    ahora = datetime.now(timezone.utc).timestamp()
    intentos = [t for t in _intentos_fallidos[identificador] if ahora - t < VENTANA_SEGUNDOS]
    _intentos_fallidos[identificador] = intentos
    if len(intentos) >= MAX_INTENTOS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "codigo": "DEMASIADOS_INTENTOS",
                "mensaje": "Demasiados intentos de inicio de sesión fallidos. Intente nuevamente en unos minutos.",
                "detalles": []
            }
        )


def _registrar_intento_fallido(identificador: str) -> None:
    """Registra una marca de tiempo tras un intento fallido."""
    ahora = datetime.now(timezone.utc).timestamp()
    _intentos_fallidos[identificador].append(ahora)


def _limpiar_intentos(identificador: str) -> None:
    """Limpia los intentos registrados tras un inicio de sesión exitoso."""
    if identificador in _intentos_fallidos:
        del _intentos_fallidos[identificador]


class AuthService:
    @staticmethod
    def login(db: Session, credenciales: LoginRequest, ip_cliente: str = "127.0.0.1") -> TokenResponse:
        """
        Autentica a un usuario aplicando mensaje genérico (sin enumeración)
        y limitación básica de intentos.
        """
        clave_rate_limit = f"{credenciales.email.strip().lower()}:{ip_cliente}"
        _verificar_rate_limit(clave_rate_limit)

        usuario = db.query(Usuario).filter(Usuario.email == credenciales.email.strip().lower()).first()

        # Mensaje idéntico si el usuario no existe, si la contraseña es errónea o si está inactivo
        if not usuario or not verificar_password(credenciales.password, usuario.password_hash) or not usuario.activo:
            _registrar_intento_fallido(clave_rate_limit)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "codigo": "NO_AUTENTICADO",
                    "mensaje": "Credenciales inválidas.",
                    "detalles": []
                }
            )

        _limpiar_intentos(clave_rate_limit)

        token_info = crear_token_acceso(
            usuario_id=usuario.usuario_id,
            claims_adicionales={"rol": usuario.rol.value}
        )

        return TokenResponse(
            token_acceso=token_info["token"],
            tipo_token="bearer",
            expira_en_minutos=settings.JWT_EXPIRATION_MINUTES
        )

    @staticmethod
    def logout(db: Session, token: str) -> None:
        """
        Revoca el token JWT actual agregando su jti a la tabla tokens_revocados (R4).
        Si el token ya fue revocado previamente, responde 401 TOKEN_REVOCADO.
        """
        try:
            payload = decodificar_token(token)
        except ValueError as e:
            if str(e) == "TOKEN_EXPIRADO":
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail={"codigo": "TOKEN_EXPIRADO", "mensaje": "El token de acceso ya expiró.", "detalles": []}
                )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"codigo": "NO_AUTENTICADO", "mensaje": "Token inválido.", "detalles": []}
            )

        jti = payload.get("jti")
        usuario_id = int(payload.get("sub", 0))
        exp_timestamp = payload.get("exp")

        if not jti or not exp_timestamp:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"codigo": "NO_AUTENTICADO", "mensaje": "Token incompleto.", "detalles": []}
            )

        # Si ya está revocado, rechazar con 401
        existente = db.query(TokenRevocado).filter(TokenRevocado.jti == jti).first()
        if existente:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"codigo": "TOKEN_REVOCADO", "mensaje": "El token ya se encuentra revocado.", "detalles": []}
            )

        expira_en = datetime.fromtimestamp(exp_timestamp, tz=timezone.utc)
        revocado = TokenRevocado(
            jti=jti,
            usuario_id=usuario_id,
            expira_en=expira_en
        )
        db.add(revocado)
        db.commit()

        # Purgar tokens vencidos en cada logout según R4
        AuthService.purgar_tokens_vencidos(db)

    @staticmethod
    def purgar_tokens_vencidos(db: Session) -> int:
        """
        Elimina los registros de TokenRevocado cuya fecha expira_en sea anterior a la actual.
        R4: Esos tokens ya serían rechazados por expirados.
        """
        ahora = datetime.now(timezone.utc)
        eliminados = (
            db.query(TokenRevocado)
            .filter(TokenRevocado.expira_en < ahora)
            .delete(synchronize_session=False)
        )
        if eliminados > 0:
            db.commit()
            logger.info(f"Purga de tokens revocados vencidos: {eliminados} registros eliminados.")
        return eliminados
