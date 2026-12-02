"""
Pruebas de la Fase 2: Autenticación, JWT, Revocación de Sesión (R4) y Permisos por Rol (R2).
"""
from datetime import datetime, timedelta, timezone
import pytest
from app.core.security import crear_token_acceso
from app.models.usuario import Usuario, RolUsuario
from app.models.token_revocado import TokenRevocado
from app.services.auth_service import AuthService


def test_login_exitoso(client):
    """Verifica inicio de sesión exitoso y formato de respuesta."""
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@blogdev.com", "password": "Admin123456!"}
    )
    assert res.status_code == 200
    data = res.json()
    assert "token_acceso" in data
    assert data["tipo_token"] == "bearer"
    assert data["expira_en_minutos"] > 0


def test_login_credenciales_invalidas_mensaje_generico(client):
    """Verifica que el error de login sea genérico (sin enumerar usuarios)."""
    # Contraseña incorrecta
    res1 = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@blogdev.com", "password": "ContraseñaFalsa123!"}
    )
    assert res1.status_code == 401
    assert res1.json()["error"]["codigo"] == "NO_AUTENTICADO"
    assert res1.json()["error"]["mensaje"] == "Credenciales inválidas."

    # Correo no existente: respuesta IDÉNTICA
    res2 = client.post(
        "/api/v1/auth/login",
        json={"email": "noexiste@blogdev.com", "password": "CualquierPassword!"}
    )
    assert res2.status_code == 401
    assert res2.json()["error"]["codigo"] == "NO_AUTENTICADO"
    assert res2.json()["error"]["mensaje"] == "Credenciales inválidas."


def test_logout_revoca_token_y_rechaza_posteriores(client, token_usuario, headers_usuario):
    """Regla R4: El logout revoca el token (204) y llamadas posteriores son 401 TOKEN_REVOCADO."""
    # 1. Petición autenticada previa exitosa
    me_antes = client.get("/api/v1/auth/me", headers=headers_usuario)
    assert me_antes.status_code == 200

    # 2. Logout revoca token y responde 204 No Content
    res_logout = client.post("/api/v1/auth/logout", headers=headers_usuario)
    assert res_logout.status_code == 204

    # 3. Llamada posterior con el mismo token debe ser rechazada con 401 TOKEN_REVOCADO
    me_despues = client.get("/api/v1/auth/me", headers=headers_usuario)
    assert me_despues.status_code == 401
    assert me_despues.json()["error"]["codigo"] == "TOKEN_REVOCADO"

    # 4. Repetir logout con el mismo token ya revocado devuelve 401 TOKEN_REVOCADO
    logout_repetido = client.post("/api/v1/auth/logout", headers=headers_usuario)
    assert logout_repetido.status_code == 401
    assert logout_repetido.json()["error"]["codigo"] == "TOKEN_REVOCADO"


def test_token_expirado_rechazado_con_401(client, db_session):
    """Regla R4: Un token vencido se rechaza con 401 TOKEN_EXPIRADO."""
    admin = db_session.query(Usuario).filter(Usuario.rol == RolUsuario.ADMINISTRADOR).first()
    # Generar token con expiración negativa (-5 minutos)
    token_vencido = crear_token_acceso(
        usuario_id=admin.usuario_id,
        expira_en_minutos=-5
    )["token"]

    headers = {"Authorization": f"Bearer {token_vencido}"}
    res = client.get("/api/v1/auth/me", headers=headers)
    assert res.status_code == 401
    assert res.json()["error"]["codigo"] == "TOKEN_EXPIRADO"


def test_purga_elimina_solo_tokens_vencidos(db_session):
    """Regla R4: La purga borra tokens con expira_en < now() y preserva los vigentes."""
    admin = db_session.query(Usuario).filter(Usuario.rol == RolUsuario.ADMINISTRADOR).first()
    ahora = datetime.now(timezone.utc)

    # Insertar un token revocado vencido hace 1 hora
    token_viejo = TokenRevocado(
        jti="jti-viejo-expirado",
        usuario_id=admin.usuario_id,
        revocado_en=ahora - timedelta(hours=2),
        expira_en=ahora - timedelta(hours=1)
    )
    # Insertar un token revocado aún vigente
    token_vigente = TokenRevocado(
        jti="jti-vigente",
        usuario_id=admin.usuario_id,
        revocado_en=ahora,
        expira_en=ahora + timedelta(minutes=25)
    )
    db_session.add_all([token_viejo, token_vigente])
    db_session.commit()

    # Ejecutar purga
    eliminados = AuthService.purgar_tokens_vencidos(db_session)
    assert eliminados == 1

    # Verificar que el token viejo desapareció y el vigente sigue
    assert db_session.query(TokenRevocado).filter(TokenRevocado.jti == "jti-viejo-expirado").first() is None
    assert db_session.query(TokenRevocado).filter(TokenRevocado.jti == "jti-vigente").first() is not None


def test_desactivacion_usuario_surte_efecto_de_inmediato(client, db_session, headers_usuario):
    """Regla R2: Si el usuario es desactivado en BD, su token activo deja de funcionar de inmediato."""
    # 1. Petición previa válida
    assert client.get("/api/v1/auth/me", headers=headers_usuario).status_code == 200

    # 2. Desactivar usuario en BD
    redactor = db_session.query(Usuario).filter(Usuario.email == "redactor@blogdev.com").first()
    redactor.activo = False
    db_session.commit()

    # 3. Petición inmediata con el mismo token debe ser rechazada
    res = client.get("/api/v1/auth/me", headers=headers_usuario)
    assert res.status_code == 401
    assert res.json()["error"]["codigo"] == "NO_AUTENTICADO"


def test_cambio_de_rol_surte_efecto_de_inmediato(client, db_session, headers_usuario):
    """Regla R2: Un cambio de rol en la BD surte efecto de inmediato en las peticiones."""
    # 1. Como USUARIO, no puede listar usuarios (403)
    res_usuarios = client.get("/api/v1/usuarios", headers=headers_usuario)
    assert res_usuarios.status_code == 403
    assert res_usuarios.json()["error"]["codigo"] == "SIN_PERMISO"

    # 2. Promover al usuario a ADMINISTRADOR directamente en BD
    redactor = db_session.query(Usuario).filter(Usuario.email == "redactor@blogdev.com").first()
    redactor.rol = RolUsuario.ADMINISTRADOR
    db_session.commit()

    # 3. Con el MISMO token, ahora la petición a /usuarios es autorizada (200)
    res_promovido = client.get("/api/v1/usuarios", headers=headers_usuario)
    assert res_promovido.status_code == 200
    assert isinstance(res_promovido.json(), list)


def test_matriz_permisos_usuarios_admin_vs_usuario(client, headers_admin, headers_usuario):
    """
    Verifica la matriz de permisos para la gestión de usuarios:
    ADMINISTRADOR: permitido.
    USUARIO: prohibido (403 SIN_PERMISO).
    """
    nuevo_usuario_data = {
        "email": "nuevoeditor@blogdev.com",
        "nombre": "Nuevo Editor",
        "password": "Password123!",
        "rol": "USUARIO"
    }

    # USUARIO intenta crear -> 403
    res_crear_user = client.post("/api/v1/usuarios", json=nuevo_usuario_data, headers=headers_usuario)
    assert res_crear_user.status_code == 403
    assert res_crear_user.json()["error"]["codigo"] == "SIN_PERMISO"

    # ADMINISTRADOR crea -> 201
    res_crear_admin = client.post("/api/v1/usuarios", json=nuevo_usuario_data, headers=headers_admin)
    assert res_crear_admin.status_code == 201
    creado = res_crear_admin.json()
    user_id = creado["usuario_id"]
    assert "password_hash" not in creado

    # USUARIO intenta editar -> 403
    res_patch_user = client.patch(f"/api/v1/usuarios/{user_id}", json={"nombre": "Nombre Editado"}, headers=headers_usuario)
    assert res_patch_user.status_code == 403

    # ADMINISTRADOR edita y desactiva -> 200
    res_patch_admin = client.patch(f"/api/v1/usuarios/{user_id}", json={"activo": False}, headers=headers_admin)
    assert res_patch_admin.status_code == 200
    assert res_patch_admin.json()["activo"] is False
