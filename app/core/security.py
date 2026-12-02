"""
Utilidades de seguridad: hashing de contraseñas, tokens JWT con jti y verificación de claves de servicio.
"""
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
import uuid
import secrets
import bcrypt
import jwt
from app.core.config import settings


def hashear_password(password: str) -> str:
    """Genera el hash seguro de una contraseña usando bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    pwd_bytes = password.encode("utf-8")[:72]
    return bcrypt.hashpw(pwd_bytes, salt).decode("utf-8")


def verificar_password(plain_password: str, hashed_password: str) -> bool:
    """Verifica si la contraseña plana coincide con el hash almacenado."""
    try:
        pwd_bytes = plain_password.encode("utf-8")[:72]
        hash_bytes = hashed_password.encode("utf-8")
        return bcrypt.checkpw(pwd_bytes, hash_bytes)
    except Exception:
        return False


def crear_token_acceso(
    usuario_id: int,
    expira_en_minutos: Optional[int] = None,
    claims_adicionales: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Genera un token JWT de acceso incluyendo:
    - sub: ID del usuario como string
    - jti: Identificador único aleatorio para la lista de revocación (R4)
    - exp: Timestamp de expiración corta
    - iat: Timestamp de emisión
    """
    ahora = datetime.now(timezone.utc)
    delta = timedelta(minutes=expira_en_minutos or settings.JWT_EXPIRATION_MINUTES)
    expira_en = ahora + delta
    jti = uuid.uuid4().hex

    payload = {
        "sub": str(usuario_id),
        "jti": jti,
        "iat": int(ahora.timestamp()),
        "exp": int(expira_en.timestamp())
    }
    if claims_adicionales:
        payload.update(claims_adicionales)

    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return {
        "token": token,
        "jti": jti,
        "expira_en": expira_en
    }


def decodificar_token(token: str) -> Dict[str, Any]:
    """
    Decodifica y valida un token JWT.
    Lanza ValueError con código específico si expiró o es inválido.
    """
    try:
        return jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM]
        )
    except jwt.ExpiredSignatureError:
        raise ValueError("TOKEN_EXPIRADO")
    except Exception:
        raise ValueError("TOKEN_INVALIDO")


def verificar_service_key(provided_key: Optional[str]) -> bool:
    """Compara la clave de servicio en tiempo constante para mitigar ataques de timing."""
    if not provided_key:
        return False
    return secrets.compare_digest(provided_key, settings.SERVICE_KEY)


# Alias de compatibilidad
hash_password = hashear_password
verificar_password = verificar_password
verify_password = verificar_password
crear_token_acceso = crear_token_acceso
create_access_token = crear_token_acceso
decodificar_token = decodificar_token
decode_access_token = decodificar_token

