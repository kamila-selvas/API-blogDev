"""
Esquemas Pydantic v2 para la entidad Usuario.
password_hash nunca se expone en ninguna respuesta.
"""
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field, EmailStr, ConfigDict
from app.models.usuario import RolUsuario


class UsuarioBase(BaseModel):
    email: EmailStr = Field(..., description="Correo electrónico único")
    nombre: str = Field(..., min_length=2, max_length=150, description="Nombre completo del usuario")
    rol: RolUsuario = Field(default=RolUsuario.USUARIO, description="Rol de acceso (ADMINISTRADOR o USUARIO)")
    activo: bool = Field(default=True, description="Estado de activación del usuario")


class UsuarioCreate(UsuarioBase):
    password: str = Field(..., min_length=8, description="Contraseña inicial del usuario (mínimo 8 caracteres)")


class UsuarioUpdate(BaseModel):
    nombre: Optional[str] = Field(None, min_length=2, max_length=150)
    rol: Optional[RolUsuario] = None
    activo: Optional[bool] = None
    password: Optional[str] = Field(None, min_length=8, description="Nueva contraseña si se desea actualizar")


class UsuarioRead(BaseModel):
    usuario_id: int
    email: EmailStr
    nombre: str
    rol: RolUsuario
    activo: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
