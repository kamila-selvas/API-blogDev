"""
Esquemas Pydantic v2 para autenticación y tokens JWT.
"""
from typing import Optional
from pydantic import BaseModel, Field, EmailStr, ConfigDict


class LoginRequest(BaseModel):
    email: EmailStr = Field(..., description="Correo electrónico del usuario")
    password: str = Field(..., min_length=1, description="Contraseña en texto plano")


class TokenResponse(BaseModel):
    token_acceso: str = Field(..., description="Token de acceso JWT")
    tipo_token: str = Field(default="bearer", description="Tipo de token HTTP")
    expira_en_minutos: int = Field(..., description="Vigencia del token en minutos")

    model_config = ConfigDict(from_attributes=True)


class TokenPayload(BaseModel):
    sub: str
    jti: str
    exp: int
    iat: int
    rol: Optional[str] = None
