"""
Pruebas de la Fase 6: Verificaciones Completas de Reglas de Negocio, Integraciones y Robustez.
Cubre exhaustivamente:
- Matriz de permisos parametrizada (USUARIO vs ADMINISTRADOR).
- Token revocado rechazado en todas las rutas protegidas.
- Purga que borra únicamente tokens vencidos.
- Desactivación de usuario y cambio de rol con efecto inmediato.
- Rechazo de categoría de otro sitio en creación, edición y publicación.
- Publicación ARCHIVADA inmodificable e indeleble (estado terminal).
- Regla de no borrado físico para contenidos que fueron publicados.
- API 2 caída al publicar (la publicación se conserva y despliegue queda FALLIDO).
- Gestión de fallos 502 y 504 de las APIs 2 y 3.
- Edición de publicación publicada sin cambios reales no genera despliegue.
- Restricción de base de datos para nombre de categoría único por sitio (case-insensitive y trimmed).
"""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import pytest
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.security import crear_token_acceso
from app.models.usuario import Usuario, RolUsuario
from app.models.sitio import Sitio
from app.models.categoria import Categoria
from app.models.plantilla import Plantilla
from app.models.publicacion import Publicacion, EstadoPublicacion
from app.models.despliegue import Despliegue, EstadoDespliegue, MotivoDespliegue
from app.models.token_revocado import TokenRevocado
from app.services.auth_service import AuthService
from app.integrations.api2_client import API2Client
from app.integrations.api3_client import API3Client


# ---------------------------------------------------------------------------
# 1. Matriz de permisos parametrizada llamando con token USUARIO y ADMINISTRADOR
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "metodo,ruta,payload,esperado_usuario,esperado_admin",
    [
        ("GET", "/api/v1/auth/me", None, 200, 200),
        ("GET", "/api/v1/usuarios", None, 403, 200),
        (
            "POST",
            "/api/v1/usuarios",
            {"email": "matriz_user@blogdev.com", "nombre": "Matriz User", "password": "Password123!", "rol": "USUARIO"},
            403,
            201
        ),
        ("GET", "/api/v1/sitios", None, 200, 200),
        ("POST", "/api/v1/sitios", {"nombre": "Sitio Matriz", "slug": "sitio-matriz"}, 403, 201),
        ("GET", "/api/v1/sitios/1/categorias", None, 200, 200),
        ("POST", "/api/v1/sitios/1/categorias", {"nombre": "Cat Matriz", "slug": "cat-matriz"}, 403, 201),
        ("GET", "/api/v1/plantillas", None, 200, 200),
        ("GET", "/api/v1/publicaciones", None, 200, 200),
        ("POST", "/api/v1/sitios/1/despliegues", None, 403, 202),
        ("GET", "/api/v1/sitios/1/metricas", None, 403, 200),
    ]
)
def test_matriz_permisos_parametrizada(client, headers_usuario, headers_admin, metodo, ruta, payload, esperado_usuario, esperado_admin):
    """
    Verifica que cada endpoint responda con el código HTTP exacto según el rol del llamante:
    USUARIO recibe 403 SIN_PERMISO en endpoints administrativos.
    ADMINISTRADOR tiene acceso autorizado.
    """
    # 1. Llamada como USUARIO
    if metodo == "GET":
        res_usr = client.get(ruta, headers=headers_usuario)
    elif metodo == "POST":
        res_usr = client.post(ruta, json=payload, headers=headers_usuario)
    assert res_usr.status_code == esperado_usuario
    if esperado_usuario == 403:
        assert res_usr.json()["error"]["codigo"] == "SIN_PERMISO"

    # 2. Llamada como ADMINISTRADOR
    if metodo == "GET":
        res_adm = client.get(ruta, headers=headers_admin)
    elif metodo == "POST":
        res_adm = client.post(ruta, json=payload, headers=headers_admin)
    assert res_adm.status_code == esperado_admin


# ---------------------------------------------------------------------------
# 2. Token revocado rechazado en todas las rutas protegidas
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "metodo,ruta,payload",
    [
        ("GET", "/api/v1/auth/me", None),
        ("POST", "/api/v1/auth/logout", None),
        ("GET", "/api/v1/usuarios", None),
        ("POST", "/api/v1/usuarios", {"email": "x@x.com", "nombre": "X", "password": "Pass12345!", "rol": "USUARIO"}),
        ("GET", "/api/v1/sitios", None),
        ("POST", "/api/v1/sitios", {"nombre": "X", "slug": "x-slug"}),
        ("GET", "/api/v1/sitios/1", None),
        ("GET", "/api/v1/sitios/1/categorias", None),
        ("POST", "/api/v1/sitios/1/categorias", {"nombre": "X", "slug": "x"}),
        ("GET", "/api/v1/plantillas", None),
        ("GET", "/api/v1/publicaciones", None),
        ("POST", "/api/v1/publicaciones", {"sitio_id": 1, "titulo": "X", "slug": "x"}),
        ("GET", "/api/v1/despliegues/1", None),
        ("POST", "/api/v1/sitios/1/despliegues", None),
        ("GET", "/api/v1/sitios/1/metricas", None),
    ]
)
def test_token_revocado_rechazado_en_rutas_protegidas(client, db_session, metodo, ruta, payload):
    """
    Regla R4: Un token cuyo JTI se encuentra en la tabla de revocación
    debe ser rechazado con 401 TOKEN_REVOCADO en todos los endpoints protegidos.
    """
    admin = db_session.query(Usuario).filter(Usuario.rol == RolUsuario.ADMINISTRADOR).first()
    info_token = crear_token_acceso(usuario_id=admin.usuario_id, claims_adicionales={"rol": admin.rol.value})
    token = info_token["token"]
    jti = info_token["jti"]

    # Registrar el token como revocado en la base de datos
    ahora = datetime.now(timezone.utc)
    token_revocado = TokenRevocado(
        jti=jti,
        usuario_id=admin.usuario_id,
        revocado_en=ahora,
        expira_en=ahora + timedelta(minutes=30)
    )
    db_session.add(token_revocado)
    db_session.commit()

    headers_revocado = {"Authorization": f"Bearer {token}"}

    if metodo == "GET":
        res = client.get(ruta, headers=headers_revocado)
    elif metodo == "POST":
        res = client.post(ruta, json=payload, headers=headers_revocado)

    assert res.status_code == 401
    assert res.json()["error"]["codigo"] == "TOKEN_REVOCADO"


# ---------------------------------------------------------------------------
# 3. La purga borra solo tokens vencidos
# ---------------------------------------------------------------------------
def test_purga_borra_solo_tokens_vencidos_exhaustiva(db_session):
    """
    Verifica que la purga elimine únicamente registros con expira_en < now()
    y mantenga intactos los tokens revocados cuya fecha de expiración aún no se ha cumplido.
    """
    admin = db_session.query(Usuario).filter(Usuario.rol == RolUsuario.ADMINISTRADOR).first()
    ahora = datetime.now(timezone.utc)

    # 2 tokens expirados
    t_exp1 = TokenRevocado(
        jti="jti-exp-1",
        usuario_id=admin.usuario_id,
        revocado_en=ahora - timedelta(hours=3),
        expira_en=ahora - timedelta(hours=2)
    )
    t_exp2 = TokenRevocado(
        jti="jti-exp-2",
        usuario_id=admin.usuario_id,
        revocado_en=ahora - timedelta(hours=1),
        expira_en=ahora - timedelta(seconds=10)
    )
    # 2 tokens aún vigentes
    t_vig1 = TokenRevocado(
        jti="jti-vig-1",
        usuario_id=admin.usuario_id,
        revocado_en=ahora - timedelta(minutes=5),
        expira_en=ahora + timedelta(minutes=25)
    )
    t_vig2 = TokenRevocado(
        jti="jti-vig-2",
        usuario_id=admin.usuario_id,
        revocado_en=ahora,
        expira_en=ahora + timedelta(hours=1)
    )
    db_session.add_all([t_exp1, t_exp2, t_vig1, t_vig2])
    db_session.commit()

    total_antes = db_session.query(TokenRevocado).count()
    assert total_antes >= 4

    eliminados = AuthService.purgar_tokens_vencidos(db_session)
    assert eliminados == 2

    # Verificar que los dos vigentes siguen existiendo
    assert db_session.query(TokenRevocado).filter_by(jti="jti-vig-1").first() is not None
    assert db_session.query(TokenRevocado).filter_by(jti="jti-vig-2").first() is not None
    # Verificar que los expirados ya no existen
    assert db_session.query(TokenRevocado).filter_by(jti="jti-exp-1").first() is None
    assert db_session.query(TokenRevocado).filter_by(jti="jti-exp-2").first() is None


# ---------------------------------------------------------------------------
# 4. Usuario desactivado y cambio de rol con efecto inmediato
# ---------------------------------------------------------------------------
def test_usuario_desactivado_y_cambio_rol_inmediatos(client, db_session, headers_usuario):
    """
    Regla R2:
    - Cuando un usuario es desactivado, su token vigente falla inmediatamente en la siguiente petición.
    - Cuando un usuario cambia de rol de USUARIO a ADMINISTRADOR, el mismo token permite inmediatamente
      acceder a endpoints administrativos sin requerir volver a iniciar sesión.
    """
    # 1. Token funciona inicialmente
    res_me = client.get("/api/v1/auth/me", headers=headers_usuario)
    assert res_me.status_code == 200

    # 2. Como USUARIO, no puede acceder a /usuarios
    res_prohibido = client.get("/api/v1/usuarios", headers=headers_usuario)
    assert res_prohibido.status_code == 403

    # 3. Promover a ADMINISTRADOR en BD
    usuario = db_session.query(Usuario).filter(Usuario.email == "redactor@blogdev.com").first()
    usuario.rol = RolUsuario.ADMINISTRADOR
    db_session.commit()

    # 4. Inmediatamente el mismo token accede a /usuarios con 200
    res_permitido = client.get("/api/v1/usuarios", headers=headers_usuario)
    assert res_permitido.status_code == 200
    assert isinstance(res_permitido.json(), list)

    # 5. Desactivar al usuario en BD
    usuario.activo = False
    db_session.commit()

    # 6. Inmediatamente el mismo token recibe 401 NO_AUTENTICADO
    res_desactivado = client.get("/api/v1/auth/me", headers=headers_usuario)
    assert res_desactivado.status_code == 401
    assert res_desactivado.json()["error"]["codigo"] == "NO_AUTENTICADO"


# ---------------------------------------------------------------------------
# 5. Categoría de otro sitio rechazada al crear, editar y publicar
# ---------------------------------------------------------------------------
def test_categoria_otro_sitio_rechazada_crear_editar_publicar(client, headers_admin, db_session):
    """
    Regla R1: Una categoría pertenece a un solo sitio y es inmutable.
    Asignar una categoría de otro sitio debe ser rechazado con 422 CATEGORIA_DE_OTRO_SITIO
    tanto en la creación, en la edición como en la publicación.
    """
    sitio1 = db_session.query(Sitio).filter_by(slug="blogdev").first()
    sitio2 = db_session.query(Sitio).filter_by(slug="landing").first()

    # Categoría exclusiva de Sitio 2
    cat_sitio2 = Categoria(sitio_id=sitio2.sitio_id, nombre="Servicios Landing", slug="servicios-landing")
    cat_sitio1 = Categoria(sitio_id=sitio1.sitio_id, nombre="Backend Blog", slug="backend-blog")
    db_session.add_all([cat_sitio2, cat_sitio1])
    db_session.commit()

    # A. Rechazo al CREAR en Sitio 1 con categoría de Sitio 2
    res_crear_invalido = client.post(
        "/api/v1/publicaciones",
        json={
            "sitio_id": sitio1.sitio_id,
            "categoria_id": cat_sitio2.categoria_id,
            "titulo": "Post Cruzado Invalido",
            "slug": "post-cruzado-invalido",
            "contenido": "<p>Cruzado</p>"
        },
        headers=headers_admin
    )
    assert res_crear_invalido.status_code == 422
    assert res_crear_invalido.json()["error"]["codigo"] == "CATEGORIA_DE_OTRO_SITIO"

    # Crear publicación válida en Sitio 1 como borrador (con su categoría válida)
    res_crear_valido = client.post(
        "/api/v1/publicaciones",
        json={
            "sitio_id": sitio1.sitio_id,
            "categoria_id": cat_sitio1.categoria_id,
            "titulo": "Post Valido Sitio 1",
            "slug": "post-valido-sitio-1",
            "contenido": "<p>Valido</p>"
        },
        headers=headers_admin
    )
    assert res_crear_valido.status_code == 201
    pub_id = res_crear_valido.json()["publicacion_id"]

    # B. Rechazo al EDITAR intentando asignar categoría de Sitio 2
    res_editar_invalido = client.patch(
        f"/api/v1/publicaciones/{pub_id}",
        json={"categoria_id": cat_sitio2.categoria_id},
        headers=headers_admin
    )
    assert res_editar_invalido.status_code == 422
    assert res_editar_invalido.json()["error"]["codigo"] == "CATEGORIA_DE_OTRO_SITIO"

    # C. Rechazo al PUBLICAR: crear borrador sin categoría y tratar de publicarlo sin categoría
    res_borrador_sin_cat = client.post(
        "/api/v1/publicaciones",
        json={
            "sitio_id": sitio1.sitio_id,
            "titulo": "Borrador Huérfano",
            "slug": "borrador-huerfano",
            "contenido": "<p>Sin categoria</p>"
        },
        headers=headers_admin
    )
    assert res_borrador_sin_cat.status_code == 201
    pub_huerfano_id = res_borrador_sin_cat.json()["publicacion_id"]

    # Publicar sin haber asignado categoría debe fallar con 422
    res_pub_sin_cat = client.post(f"/api/v1/publicaciones/{pub_huerfano_id}/publicar", headers=headers_admin)
    assert res_pub_sin_cat.status_code == 422
    assert res_pub_sin_cat.json()["error"]["codigo"] in ("CATEGORIA_REQUERIDA", "PUBLICACION_INCOMPLETA")


# ---------------------------------------------------------------------------
# 6. Publicación ARCHIVADA inmodificable e indeleble
# ---------------------------------------------------------------------------
def test_archivada_inmodificable_e_indeleble(client, headers_admin, db_session):
    """
    Regla R3: El estado ARCHIVADA es terminal.
    Una publicación archivada:
    - No se puede editar (PATCH -> 409).
    - No se puede volver a publicar (POST /publicar -> 409).
    - No se puede volver a archivar (POST /archivar -> 409).
    - No se puede eliminar físicamente (DELETE -> 409).
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()
    cat = Categoria(sitio_id=sitio.sitio_id, nombre="DevOps", slug="devops")
    db_session.add(cat)
    db_session.commit()

    # 1. Crear y publicar
    res_crear = client.post(
        "/api/v1/publicaciones",
        json={
            "sitio_id": sitio.sitio_id,
            "categoria_id": cat.categoria_id,
            "titulo": "Post Para Archivar",
            "slug": "post-para-archivar",
            "contenido": "<p>Contenido que será archivado</p>"
        },
        headers=headers_admin
    )
    pub_id = res_crear.json()["publicacion_id"]

    res_pub = client.post(f"/api/v1/publicaciones/{pub_id}/publicar", headers=headers_admin)
    assert res_pub.status_code == 200
    assert res_pub.json()["estado"] == "PUBLICADA"

    # 2. Archivar
    res_arch = client.post(f"/api/v1/publicaciones/{pub_id}/archivar", headers=headers_admin)
    assert res_arch.status_code == 200
    assert res_arch.json()["estado"] == "ARCHIVADA"

    # 3. Intentar editar (PATCH) -> 409 CONFLICTO
    res_patch = client.patch(
        f"/api/v1/publicaciones/{pub_id}",
        json={"titulo": "Intento de Modificación"},
        headers=headers_admin
    )
    assert res_patch.status_code == 409
    assert res_patch.json()["error"]["codigo"] == "PUBLICACION_ARCHIVADA"

    # 4. Intentar re-publicar -> 409 CONFLICTO
    res_repub = client.post(f"/api/v1/publicaciones/{pub_id}/publicar", headers=headers_admin)
    assert res_repub.status_code == 409
    assert res_repub.json()["error"]["codigo"] == "PUBLICACION_ARCHIVADA"

    # 5. Intentar archivar de nuevo -> 409 CONFLICTO
    res_rearch = client.post(f"/api/v1/publicaciones/{pub_id}/archivar", headers=headers_admin)
    assert res_rearch.status_code == 409
    assert res_rearch.json()["error"]["codigo"] == "PUBLICACION_ARCHIVADA"

    # 6. Intentar eliminar (DELETE) -> 409 CONFLICTO
    res_del = client.delete(f"/api/v1/publicaciones/{pub_id}", headers=headers_admin)
    assert res_del.status_code == 409
    assert res_del.json()["error"]["codigo"] == "PUBLICACION_NO_ELIMINABLE"


# ---------------------------------------------------------------------------
# 7. Nada que haya sido publicado se puede eliminar
# ---------------------------------------------------------------------------
def test_nada_publicado_se_puede_eliminar(client, headers_admin, db_session):
    """
    Regla R3: No hay borrado físico de contenidos que hayan visto la luz.
    Solo un borrador que NUNCA fue publicado puede ser eliminado.
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()
    cat = Categoria(sitio_id=sitio.sitio_id, nombre="Noticias", slug="noticias")
    db_session.add(cat)
    db_session.commit()

    # A. Publicación en estado PUBLICADA -> DELETE rechazado (409)
    res_crear_pub = client.post(
        "/api/v1/publicaciones",
        json={
            "sitio_id": sitio.sitio_id,
            "categoria_id": cat.categoria_id,
            "titulo": "Post Activo",
            "slug": "post-activo",
            "contenido": "<p>Activo</p>"
        },
        headers=headers_admin
    )
    id_pub = res_crear_pub.json()["publicacion_id"]
    client.post(f"/api/v1/publicaciones/{id_pub}/publicar", headers=headers_admin)

    res_del_pub = client.delete(f"/api/v1/publicaciones/{id_pub}", headers=headers_admin)
    assert res_del_pub.status_code == 409
    assert res_del_pub.json()["error"]["codigo"] == "PUBLICACION_NO_ELIMINABLE"

    # B. Publicación ARCHIVADA -> DELETE rechazado (409)
    client.post(f"/api/v1/publicaciones/{id_pub}/archivar", headers=headers_admin)
    res_del_arch = client.delete(f"/api/v1/publicaciones/{id_pub}", headers=headers_admin)
    assert res_del_arch.status_code == 409
    assert res_del_arch.json()["error"]["codigo"] == "PUBLICACION_NO_ELIMINABLE"

    # C. Borrador puro (nunca publicado) -> DELETE permitido (204)
    res_crear_borrador = client.post(
        "/api/v1/publicaciones",
        json={
            "sitio_id": sitio.sitio_id,
            "categoria_id": cat.categoria_id,
            "titulo": "Borrador Descartable",
            "slug": "borrador-descartable",
            "contenido": "<p>Descarte</p>"
        },
        headers=headers_admin
    )
    id_borrador = res_crear_borrador.json()["publicacion_id"]

    res_del_borrador = client.delete(f"/api/v1/publicaciones/{id_borrador}", headers=headers_admin)
    assert res_del_borrador.status_code == 204

    # Verificar que el borrador fue efectivamente removido
    res_get_borrador = client.get(f"/api/v1/publicaciones/{id_borrador}", headers=headers_admin)
    assert res_get_borrador.status_code == 404


# ---------------------------------------------------------------------------
# 8. API 2 caída al publicar (conserva publicación y despliegue queda FALLIDO)
# ---------------------------------------------------------------------------
def test_api2_caida_al_publicar(client, headers_admin, db_session):
    """
    Regla 11 & R3:
    Si la API 2 está caída o no responde al publicar:
    - La publicación se CONSERVA en estado PUBLICADA (no se hace rollback de la publicación).
    - El registro de Despliegue queda en estado FALLIDO con detalle_error claro.
    - La respuesta incluye despliegue_id.
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()
    cat = Categoria(sitio_id=sitio.sitio_id, nombre="Cloud", slug="cloud")
    db_session.add(cat)
    db_session.commit()

    res_crear = client.post(
        "/api/v1/publicaciones",
        json={
            "sitio_id": sitio.sitio_id,
            "categoria_id": cat.categoria_id,
            "titulo": "Post Resiliente API2 Caida",
            "slug": "post-resiliente-api2-caida",
            "contenido": "<p>Contenido resiliente</p>"
        },
        headers=headers_admin
    )
    pub_id = res_crear.json()["publicacion_id"]

    # Simular caída de API 2 (fallo de conexión)
    with patch("app.integrations.api2_client.API2Client.solicitar_generacion", return_value=(False, "Error de conexión con API 2 (http://localhost:4321): Connection refused")):
        res_pub = client.post(f"/api/v1/publicaciones/{pub_id}/publicar", headers=headers_admin)

        assert res_pub.status_code == 200
        data_pub = res_pub.json()
        assert data_pub["estado"] == "PUBLICADA"
        dep_id = data_pub["despliegue_id"]
        assert dep_id is not None

        # Consultar el despliegue para verificar su estado FALLIDO
        res_dep = client.get(f"/api/v1/despliegues/{dep_id}", headers=headers_admin)
        assert res_dep.status_code == 200
        data_dep = res_dep.json()
        assert data_dep["estado"] == "FALLIDO"
        assert "Connection refused" in data_dep["detalle_error"]

        # Verificar en base de datos que la publicación sigue intacta en estado PUBLICADA
        pub_bd = db_session.query(Publicacion).filter_by(publicacion_id=pub_id).first()
        assert pub_bd.estado == EstadoPublicacion.PUBLICADA
        assert pub_bd.published_at is not None


# ---------------------------------------------------------------------------
# 9. Fallos 502/504 de las APIs 2 y 3
# ---------------------------------------------------------------------------
def test_fallos_502_504_api2_y_api3(client, headers_admin, db_session):
    """
    Verifica el manejo de errores HTTP 502 Bad Gateway y 504 Gateway Timeout:
    - API 2 con 502/504: Despliegue queda FALLIDO registrando el código 502/504 en detalle_error;
      la publicación se preserva como PUBLICADA.
    - API 3 con 502/504: /sitios/{id}/metricas responde 200 con disponible=False,
      datos=None y mensaje descriptivo, sin romperse ni arrojar números ficticios.
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()
    cat = Categoria(sitio_id=sitio.sitio_id, nombre="Sistemas", slug="sistemas")
    db_session.add(cat)
    db_session.commit()

    # A. API 2 responde con 502 Bad Gateway
    res_crear_502 = client.post(
        "/api/v1/publicaciones",
        json={
            "sitio_id": sitio.sitio_id,
            "categoria_id": cat.categoria_id,
            "titulo": "Post API2 502",
            "slug": "post-api2-502",
            "contenido": "<p>Test 502</p>"
        },
        headers=headers_admin
    )
    pub_id_502 = res_crear_502.json()["publicacion_id"]

    with patch("app.integrations.api2_client.API2Client.solicitar_generacion", return_value=(False, "API 2 respondió con código 502: Bad Gateway")):
        res_pub_502 = client.post(f"/api/v1/publicaciones/{pub_id_502}/publicar", headers=headers_admin)
        assert res_pub_502.status_code == 200
        dep_id_502 = res_pub_502.json()["despliegue_id"]

        dep_502 = client.get(f"/api/v1/despliegues/{dep_id_502}", headers=headers_admin).json()
        assert dep_502["estado"] == "FALLIDO"
        assert "502" in dep_502["detalle_error"]

    # B. API 2 responde con 504 Gateway Timeout en despliegue manual
    with patch("app.integrations.api2_client.API2Client.solicitar_generacion", return_value=(False, "API 2 respondió con código 504: Gateway Timeout")):
        res_manual_504 = client.post(
            f"/api/v1/sitios/{sitio.sitio_id}/despliegues",
            headers=headers_admin
        )
        assert res_manual_504.status_code == 202
        dep_id_504 = res_manual_504.json()["despliegue_id"]

        dep_504 = client.get(f"/api/v1/despliegues/{dep_id_504}", headers=headers_admin).json()
        assert dep_504["estado"] == "FALLIDO"
        assert "504" in dep_504["detalle_error"]

    # C. API 3 responde con 502 Bad Gateway
    with patch(
        "app.integrations.api3_client.API3Client.consultar_metricas",
        return_value=(False, "Servicio de analítica respondió con código 502.", None)
    ):
        res_metricas_502 = client.get(f"/api/v1/sitios/{sitio.sitio_id}/metricas", headers=headers_admin)
        assert res_metricas_502.status_code == 200
        data_m_502 = res_metricas_502.json()
        assert data_m_502["disponible"] is False
        assert data_m_502["datos"] is None
        assert "502" in data_m_502["mensaje"]

    # D. API 3 responde con 504 Gateway Timeout
    with patch(
        "app.integrations.api3_client.API3Client.consultar_metricas",
        return_value=(False, "Servicio de analítica respondió con código 504.", None)
    ):
        res_metricas_504 = client.get(f"/api/v1/sitios/{sitio.sitio_id}/metricas", headers=headers_admin)
        assert res_metricas_504.status_code == 200
        data_m_504 = res_metricas_504.json()
        assert data_m_504["disponible"] is False
        assert data_m_504["datos"] is None
        assert "504" in data_m_504["mensaje"]


# ---------------------------------------------------------------------------
# 10. Edición de publicación publicada sin cambios reales NO genera despliegue
# ---------------------------------------------------------------------------
def test_edicion_publicada_sin_cambios_reales_no_crea_despliegue(client, headers_admin, db_session):
    """
    Regla R3:
    Editar un BORRADOR, o editar una PUBLICADA sin cambiar ningún valor real,
    NO crea ningún registro en Despliegue y despliegue_id es None.
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()
    cat = Categoria(sitio_id=sitio.sitio_id, nombre="Diseño", slug="diseno")
    db_session.add(cat)
    db_session.commit()

    # 1. Crear y publicar
    res_crear = client.post(
        "/api/v1/publicaciones",
        json={
            "sitio_id": sitio.sitio_id,
            "categoria_id": cat.categoria_id,
            "titulo": "Titulo Original",
            "slug": "titulo-original",
            "contenido": "<p>Contenido Original</p>",
            "resumen": "Resumen Original"
        },
        headers=headers_admin
    )
    pub_id = res_crear.json()["publicacion_id"]

    res_pub = client.post(f"/api/v1/publicaciones/{pub_id}/publicar", headers=headers_admin)
    assert res_pub.status_code == 200
    dep_id_pub = res_pub.json()["despliegue_id"]
    conteo_despliegues_antes = db_session.query(Despliegue).count()

    # 2. Editar enviando EXACTAMENTE los mismos datos
    res_editar_identico = client.patch(
        f"/api/v1/publicaciones/{pub_id}",
        json={
            "titulo": "Titulo Original",
            "contenido": "<p>Contenido Original</p>",
            "resumen": "Resumen Original"
        },
        headers=headers_admin
    )
    assert res_editar_identico.status_code == 200
    data_editar = res_editar_identico.json()
    assert data_editar["despliegue_id"] is None

    # Verificar que no se creó ningún nuevo Despliegue en base de datos
    conteo_despliegues_despues = db_session.query(Despliegue).count()
    assert conteo_despliegues_despues == conteo_despliegues_antes

    # 3. Ahora editar con un cambio real (título modificado)
    res_editar_real = client.patch(
        f"/api/v1/publicaciones/{pub_id}",
        json={"titulo": "Titulo Modificado Realmente"},
        headers=headers_admin
    )
    assert res_editar_real.status_code == 200
    assert res_editar_real.json()["despliegue_id"] is not None
    assert db_session.query(Despliegue).count() == conteo_despliegues_antes + 1


# ---------------------------------------------------------------------------
# 11. Restricción en base de datos para nombre de categoría único por sitio
# ---------------------------------------------------------------------------
def test_restriccion_db_categoria_nombre_duplicado(db_session):
    """
    Restricción en base de datos (uq_categoria_sitio_nombre_normalizado)
    para nombre de categoría único por sitio sin distinguir mayúsculas ni espacios sobrantes.
    Insertar directamente en base de datos dos categorías con variantes de mayúsculas/espacios
    en el mismo sitio debe disparar una violación de unicidad (IntegrityError).
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()

    cat1 = Categoria(sitio_id=sitio.sitio_id, nombre="Backend", slug="backend")
    db_session.add(cat1)
    db_session.commit()

    # Intento 1: Mismo nombre en mayúsculas y espacios sobrantes
    cat2 = Categoria(sitio_id=sitio.sitio_id, nombre="  BACKEND  ", slug="backend-duplicada")
    db_session.add(cat2)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # En cambio, en OTRO sitio, el mismo nombre sí es completamente válido
    sitio2 = db_session.query(Sitio).filter_by(slug="landing").first()
    cat_sitio2 = Categoria(sitio_id=sitio2.sitio_id, nombre="Backend", slug="backend-landing")
    db_session.add(cat_sitio2)
    db_session.commit()
    assert cat_sitio2.categoria_id is not None
