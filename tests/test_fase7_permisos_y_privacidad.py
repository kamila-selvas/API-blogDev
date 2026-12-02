"""
Pruebas de la Fase 7: Matriz de permisos exhaustiva, validación de token revocado
y aislamiento estricto de privacidad (Reglas R2, R3, R4).

Casos cubiertos:
1. Matriz de permisos parametrizada (USUARIO vs ADMINISTRADOR) para:
   - POST /publicaciones/{id}/publicar (403 vs 200)
   - POST /publicaciones/{id}/archivar (403 vs 200)
   - DELETE /publicaciones/{id} (403 vs 204)
   - PATCH /sitios/{id} (403 vs 200)
   - PATCH /categorias/{id} (403 vs 200)
   - PATCH /usuarios/{id} (403 vs 200)
   - DELETE /categorias/{id} (403 vs 204)
   - GET /sitios/{sitio_id}/despliegues (403 vs 200)
   - GET /despliegues/{id} (403 vs 200)
   - POST /despliegues/{id}/resultado con y sin X-Service-Key (401 vs 200)
   - GET /exportacion/sitios/{sitio_id} con y sin X-Service-Key (401 vs 200)
   - PATCH de una publicación PUBLICADA (404 para USUARIO vs 200 para ADMINISTRADOR)
2. Token revocado rechazado con 401 TOKEN_REVOCADO en:
   - POST /publicaciones/{id}/publicar
   - POST /publicaciones/{id}/archivar
   - PATCH /publicaciones/{id}
   - DELETE /publicaciones/{id}
   - GET /publicaciones/{id}/previsualizacion
3. Privacidad y aislamiento estricto:
   - Un USUARIO no puede ver (404) ni editar (404) un borrador ajeno.
   - Un USUARIO no puede ver (404) ni editar (404) una publicación que el administrador ya publicó.
   - Un USUARIO no ve publicaciones ajenas ni publicadas en su listado de publicaciones.
"""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import pytest

from app.core.config import settings
from app.core.security import crear_token_acceso, hashear_password
from app.models.usuario import Usuario, RolUsuario
from app.models.sitio import Sitio
from app.models.categoria import Categoria
from app.models.plantilla import Plantilla
from app.models.publicacion import Publicacion, EstadoPublicacion
from app.models.despliegue import Despliegue, EstadoDespliegue, MotivoDespliegue
from app.models.token_revocado import TokenRevocado


# ===========================================================================
# 1. Matriz de permisos parametrizada (Rutas exclusivas del Administrador)
# ===========================================================================
def test_matriz_permisos_rutas_administrativas_publicar_archivar_eliminar(
    client, headers_usuario, headers_admin, db_session
):
    """
    Verifica que las acciones exclusivas de publicación, archivado y eliminación
    respondan 403 SIN_PERMISO para USUARIO y tengan éxito para ADMINISTRADOR.
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()
    cat = Categoria(sitio_id=sitio.sitio_id, nombre="DevOps Matriz", slug="devops-matriz")
    db_session.add(cat)
    db_session.commit()

    # 1. POST publicar: borrador listo para publicar
    res_draft = client.post(
        "/api/v1/publicaciones",
        json={
            "sitio_id": sitio.sitio_id,
            "categoria_id": cat.categoria_id,
            "titulo": "Borrador Para Publicar Permisos",
            "slug": "borrador-permisos-pub",
            "contenido": "<p>Contenido</p>"
        },
        headers=headers_admin
    )
    pub_id = res_draft.json()["publicacion_id"]

    # USUARIO intenta publicar -> 403
    res_pub_usr = client.post(f"/api/v1/publicaciones/{pub_id}/publicar", headers=headers_usuario)
    assert res_pub_usr.status_code == 403
    assert res_pub_usr.json()["error"]["codigo"] == "SIN_PERMISO"

    # ADMINISTRADOR publica -> 200
    res_pub_adm = client.post(f"/api/v1/publicaciones/{pub_id}/publicar", headers=headers_admin)
    assert res_pub_adm.status_code == 200
    assert res_pub_adm.json()["estado"] == "PUBLICADA"

    # 2. POST archivar: la publicación ahora está PUBLICADA
    # USUARIO intenta archivar -> 403
    res_arch_usr = client.post(f"/api/v1/publicaciones/{pub_id}/archivar", headers=headers_usuario)
    assert res_arch_usr.status_code == 403
    assert res_arch_usr.json()["error"]["codigo"] == "SIN_PERMISO"

    # ADMINISTRADOR archiva -> 200
    res_arch_adm = client.post(f"/api/v1/publicaciones/{pub_id}/archivar", headers=headers_admin)
    assert res_arch_adm.status_code == 200
    assert res_arch_adm.json()["estado"] == "ARCHIVADA"

    # 3. DELETE de publicaciones: borrador nunca publicado
    res_draft_del = client.post(
        "/api/v1/publicaciones",
        json={
            "sitio_id": sitio.sitio_id,
            "categoria_id": cat.categoria_id,
            "titulo": "Borrador Para Eliminar Permisos",
            "slug": "borrador-permisos-del",
            "contenido": "<p>Eliminar</p>"
        },
        headers=headers_admin
    )
    draft_del_id = res_draft_del.json()["publicacion_id"]

    # USUARIO intenta eliminar -> 403
    res_del_usr = client.delete(f"/api/v1/publicaciones/{draft_del_id}", headers=headers_usuario)
    assert res_del_usr.status_code == 403
    assert res_del_usr.json()["error"]["codigo"] == "SIN_PERMISO"

    # ADMINISTRADOR elimina -> 204
    res_del_adm = client.delete(f"/api/v1/publicaciones/{draft_del_id}", headers=headers_admin)
    assert res_del_adm.status_code == 204


@pytest.mark.parametrize(
    "metodo,ruta,payload,esperado_usuario,esperado_admin",
    [
        ("PATCH", "/api/v1/sitios/1", {"nombre": "BlogDev Modificado"}, 403, 200),
        ("PATCH", "/api/v1/categorias/1", {"nombre": "Categoria Modificada"}, 403, 200),
        ("PATCH", "/api/v1/usuarios/2", {"nombre": "Redactor Modificado"}, 403, 200),
        ("DELETE", "/api/v1/categorias/1", None, 403, 204),
        ("GET", "/api/v1/sitios/1/despliegues", None, 403, 200),
        ("GET", "/api/v1/despliegues/1", None, 403, 200),
    ]
)
def test_matriz_permisos_rutas_administrativas_entidades(
    client, headers_usuario, headers_admin, db_session, metodo, ruta, payload, esperado_usuario, esperado_admin
):
    """
    Verifica que las rutas administrativas de sitios, categorías, usuarios y despliegues
    retornen estrictamente 403 SIN_PERMISO para USUARIO y tengan éxito para ADMINISTRADOR.
    """
    sitio = db_session.query(Sitio).filter_by(sitio_id=1).first()
    # Asegurar que categoría 1 existe y no tiene publicaciones asociadas para permitir DELETE
    cat1 = db_session.query(Categoria).filter_by(categoria_id=1).first()
    if not cat1:
        cat1 = Categoria(categoria_id=1, sitio_id=sitio.sitio_id, nombre="Cat 1", slug="cat-1")
        db_session.add(cat1)

    # Asegurar que despliegue 1 existe para permitir GET
    dep1 = db_session.query(Despliegue).filter_by(despliegue_id=1).first()
    if not dep1:
        admin = db_session.query(Usuario).filter(Usuario.rol == RolUsuario.ADMINISTRADOR).first()
        dep1 = Despliegue(
            despliegue_id=1,
            sitio_id=sitio.sitio_id,
            motivo=MotivoDespliegue.MANUAL,
            solicitado_por=admin.usuario_id,
            estado=EstadoDespliegue.COMPLETADO
        )
        db_session.add(dep1)
    db_session.commit()

    # 1. Petición como USUARIO -> 403
    if metodo == "GET":
        res_usr = client.get(ruta, headers=headers_usuario)
    elif metodo == "PATCH":
        res_usr = client.patch(ruta, json=payload, headers=headers_usuario)
    elif metodo == "DELETE":
        res_usr = client.delete(ruta, headers=headers_usuario)

    assert res_usr.status_code == esperado_usuario
    assert res_usr.json()["error"]["codigo"] == "SIN_PERMISO"

    # 2. Petición como ADMINISTRADOR -> éxito
    if metodo == "GET":
        res_adm = client.get(ruta, headers=headers_admin)
    elif metodo == "PATCH":
        res_adm = client.patch(ruta, json=payload, headers=headers_admin)
    elif metodo == "DELETE":
        res_adm = client.delete(ruta, headers=headers_admin)

    assert res_adm.status_code == esperado_admin


def test_permisos_patch_publicacion_publicada(client, headers_usuario, headers_admin, db_session):
    """
    Verifica los permisos al hacer PATCH de una publicación PUBLICADA:
    - ADMINISTRADOR: Puede modificarla (200 OK) y genera automáticamente un despliegue de edición.
    - USUARIO: No tiene permitido ver ni editar contenidos ya publicados -> 404 NO_ENCONTRADO.
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()
    cat = Categoria(sitio_id=sitio.sitio_id, nombre="Arquitectura", slug="arquitectura")
    db_session.add(cat)
    db_session.commit()

    # Crear y publicar un post
    res_crear = client.post(
        "/api/v1/publicaciones",
        json={
            "sitio_id": sitio.sitio_id,
            "categoria_id": cat.categoria_id,
            "titulo": "Post Publicado Para Edicion",
            "slug": "post-pub-edicion",
            "contenido": "<p>Contenido original publicado</p>"
        },
        headers=headers_admin
    )
    pub_id = res_crear.json()["publicacion_id"]

    res_pub = client.post(f"/api/v1/publicaciones/{pub_id}/publicar", headers=headers_admin)
    assert res_pub.status_code == 200
    assert res_pub.json()["estado"] == "PUBLICADA"

    # 1. USUARIO intenta editar la publicación PUBLICADA -> 404 NO_ENCONTRADO (R2/R3)
    res_patch_usr = client.patch(
        f"/api/v1/publicaciones/{pub_id}",
        json={"titulo": "Intento de Edicion Usuario"},
        headers=headers_usuario
    )
    assert res_patch_usr.status_code == 404
    assert res_patch_usr.json()["error"]["codigo"] == "NO_ENCONTRADO"

    # 2. ADMINISTRADOR edita la publicación PUBLICADA -> 200 OK
    res_patch_adm = client.patch(
        f"/api/v1/publicaciones/{pub_id}",
        json={"titulo": "Edición Exitosa Por Administrador"},
        headers=headers_admin
    )
    assert res_patch_adm.status_code == 200
    assert res_patch_adm.json()["titulo"] == "Edición Exitosa Por Administrador"
    assert res_patch_adm.json()["despliegue_id"] is not None


def test_endpoints_integracion_con_y_sin_service_key(client, headers_usuario, headers_admin, db_session):
    """
    Verifica que POST /despliegues/{id}/resultado y GET /exportacion/sitios/{sitio_id}:
    - Sin X-Service-Key (o con tokens Bearer de usuario/admin): rechazan con 401 NO_AUTENTICADO.
    - Con X-Service-Key válida: responden 200 OK.
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()
    admin = db_session.query(Usuario).filter(Usuario.rol == RolUsuario.ADMINISTRADOR).first()

    # Crear un despliegue en estado SOLICITADO
    dep = Despliegue(
        sitio_id=sitio.sitio_id,
        motivo=MotivoDespliegue.MANUAL,
        solicitado_por=admin.usuario_id,
        estado=EstadoDespliegue.SOLICITADO
    )
    db_session.add(dep)
    db_session.commit()
    dep_id = dep.despliegue_id

    # -------------------------------------------------------------
    # A. POST /despliegues/{id}/resultado (Callback de API 2)
    # -------------------------------------------------------------
    payload_callback = {"estado": "COMPLETADO", "url_resultado": "https://blogdev.vercel.app"}

    # 1. Llamada por USUARIO (sin X-Service-Key) -> 401
    res_cb_usr = client.post(f"/api/v1/despliegues/{dep_id}/resultado", json=payload_callback, headers=headers_usuario)
    assert res_cb_usr.status_code == 401
    assert res_cb_usr.json()["error"]["codigo"] == "NO_AUTENTICADO"

    # 2. Llamada por ADMINISTRADOR (sin X-Service-Key) -> 401
    res_cb_adm = client.post(f"/api/v1/despliegues/{dep_id}/resultado", json=payload_callback, headers=headers_admin)
    assert res_cb_adm.status_code == 401
    assert res_cb_adm.json()["error"]["codigo"] == "NO_AUTENTICADO"

    # 3. Llamada anónima sin cabecera -> 401
    res_cb_anon = client.post(f"/api/v1/despliegues/{dep_id}/resultado", json=payload_callback)
    assert res_cb_anon.status_code == 401

    # 4. Llamada con X-Service-Key válida -> 200 OK
    res_cb_service = client.post(
        f"/api/v1/despliegues/{dep_id}/resultado",
        json=payload_callback,
        headers={"X-Service-Key": settings.SERVICE_KEY}
    )
    assert res_cb_service.status_code == 200
    assert res_cb_service.json()["estado"] == "COMPLETADO"

    # -------------------------------------------------------------
    # B. GET /exportacion/sitios/{sitio_id}
    # -------------------------------------------------------------
    # 1. Llamada por USUARIO (sin X-Service-Key) -> 401
    res_exp_usr = client.get(f"/api/v1/exportacion/sitios/{sitio.sitio_id}", headers=headers_usuario)
    assert res_exp_usr.status_code == 401
    assert res_exp_usr.json()["error"]["codigo"] == "NO_AUTENTICADO"

    # 2. Llamada por ADMINISTRADOR (sin X-Service-Key) -> 401
    res_exp_adm = client.get(f"/api/v1/exportacion/sitios/{sitio.sitio_id}", headers=headers_admin)
    assert res_exp_adm.status_code == 401
    assert res_exp_adm.json()["error"]["codigo"] == "NO_AUTENTICADO"

    # 3. Llamada con X-Service-Key válida -> 200 OK
    res_exp_service = client.get(
        f"/api/v1/exportacion/sitios/{sitio.sitio_id}",
        headers={"X-Service-Key": settings.SERVICE_KEY}
    )
    assert res_exp_service.status_code == 200
    assert "publicaciones" in res_exp_service.json()


# ===========================================================================
# 2. Token revocado rechazado con 401 en ciclo de vida y previsualización
# ===========================================================================
@pytest.mark.parametrize(
    "accion,metodo,payload",
    [
        ("publicar", "POST", None),
        ("archivar", "POST", None),
        ("editar", "PATCH", {"titulo": "Nuevo Titulo Con Token Revocado"}),
        ("eliminar", "DELETE", None),
        ("previsualizar", "GET", None),
    ]
)
def test_token_revocado_rechazado_en_ciclo_de_vida_publicaciones(
    client, db_session, accion, metodo, payload
):
    """
    Regla R4: Verifica que un token JWT revocado sea rechazado con 401 TOKEN_REVOCADO
    en: publicar, archivar, PATCH y DELETE de publicaciones, y en previsualización.
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()
    admin = db_session.query(Usuario).filter(Usuario.rol == RolUsuario.ADMINISTRADOR).first()
    cat = Categoria(sitio_id=sitio.sitio_id, nombre="Seguridad Token", slug="seguridad-token")
    db_session.add(cat)
    db_session.commit()

    # Crear una publicación borrador
    pub = Publicacion(
        sitio_id=sitio.sitio_id,
        categoria_id=cat.categoria_id,
        plantilla_id=1,
        autor_id=admin.usuario_id,
        titulo="Post Test Token Revocado",
        slug="post-test-token-revocado",
        contenido="<p>Prueba revocacion</p>",
        estado=EstadoPublicacion.BORRADOR
    )
    db_session.add(pub)
    db_session.commit()
    pub_id = pub.publicacion_id

    # Crear un token para el administrador y revocarlo
    info_token = crear_token_acceso(usuario_id=admin.usuario_id, claims_adicionales={"rol": admin.rol.value})
    token = info_token["token"]
    jti = info_token["jti"]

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

    # Determinar la ruta correspondiente
    if accion == "publicar":
        ruta = f"/api/v1/publicaciones/{pub_id}/publicar"
    elif accion == "archivar":
        ruta = f"/api/v1/publicaciones/{pub_id}/archivar"
    elif accion == "editar":
        ruta = f"/api/v1/publicaciones/{pub_id}"
    elif accion == "eliminar":
        ruta = f"/api/v1/publicaciones/{pub_id}"
    elif accion == "previsualizar":
        ruta = f"/api/v1/publicaciones/{pub_id}/previsualizacion"

    # Ejecutar petición con token revocado
    if metodo == "GET":
        res = client.get(ruta, headers=headers_revocado)
    elif metodo == "POST":
        res = client.post(ruta, json=payload, headers=headers_revocado)
    elif metodo == "PATCH":
        res = client.patch(ruta, json=payload, headers=headers_revocado)
    elif metodo == "DELETE":
        res = client.delete(ruta, headers=headers_revocado)

    assert res.status_code == 401
    assert res.json()["error"]["codigo"] == "TOKEN_REVOCADO"


# ===========================================================================
# 3. Aislamiento y Privacidad Estricta (Borrador ajeno y post publicado)
# ===========================================================================
def test_usuario_no_puede_ver_ni_editar_borrador_ajeno(client, headers_usuario, db_session):
    """
    Regla R2:
    Un USUARIO no puede ver ni editar un borrador ajeno.
    Cualquier intento de GET, PATCH o previsualización de un borrador de otro autor
    devuelve 404 NO_ENCONTRADO, sin filtrar metadatos.
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()
    admin = db_session.query(Usuario).filter(Usuario.rol == RolUsuario.ADMINISTRADOR).first()
    cat = Categoria(sitio_id=sitio.sitio_id, nombre="Borradores Ajenos", slug="borradores-ajenos")
    db_session.add(cat)
    db_session.commit()

    # 1. Crear un borrador perteneciente al ADMINISTRADOR
    borrador_admin = Publicacion(
        sitio_id=sitio.sitio_id,
        categoria_id=cat.categoria_id,
        plantilla_id=1,
        autor_id=admin.usuario_id,
        titulo="Borrador Secreto del Administrador",
        slug="borrador-secreto-admin",
        contenido="<p>Confidencial</p>",
        estado=EstadoPublicacion.BORRADOR
    )
    db_session.add(borrador_admin)
    db_session.commit()
    id_ajeno = borrador_admin.publicacion_id

    # 2. El USUARIO intenta consultar el detalle (GET) -> 404 NO_ENCONTRADO
    res_get = client.get(f"/api/v1/publicaciones/{id_ajeno}", headers=headers_usuario)
    assert res_get.status_code == 404
    assert res_get.json()["error"]["codigo"] == "NO_ENCONTRADO"

    # 3. El USUARIO intenta editar el borrador ajeno (PATCH) -> 404 NO_ENCONTRADO
    res_patch = client.patch(
        f"/api/v1/publicaciones/{id_ajeno}",
        json={"titulo": "Intento de Modificación Ilegítima"},
        headers=headers_usuario
    )
    assert res_patch.status_code == 404
    assert res_patch.json()["error"]["codigo"] == "NO_ENCONTRADO"

    # 4. El USUARIO intenta previsualizar el borrador ajeno -> 404 NO_ENCONTRADO
    res_prev = client.get(f"/api/v1/publicaciones/{id_ajeno}/previsualizacion", headers=headers_usuario)
    assert res_prev.status_code == 404
    assert res_prev.json()["error"]["codigo"] == "NO_ENCONTRADO"

    # 5. El borrador ajeno NO debe figurar en el listado de publicaciones del USUARIO
    res_list = client.get("/api/v1/publicaciones", headers=headers_usuario)
    assert res_list.status_code == 200
    ids_en_lista = [p["publicacion_id"] for p in res_list.json()]
    assert id_ajeno not in ids_en_lista


def test_usuario_no_puede_ver_ni_editar_publicacion_ya_publicada(
    client, headers_usuario, headers_admin, db_session
):
    """
    Reglas R2 y R3:
    Un USUARIO puede crear y editar su propio borrador.
    Una vez que el ADMINISTRADOR publica dicho borrador:
    - El USUARIO ya no puede consultar el detalle: GET -> 404 NO_ENCONTRADO.
    - El USUARIO ya no puede editarlo: PATCH -> 404 NO_ENCONTRADO.
    - El USUARIO ya no puede previsualizarlo: GET .../previsualizacion -> 404 NO_ENCONTRADO.
    - La publicación ya no aparece en el listado de publicaciones del USUARIO.
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()
    cat = Categoria(sitio_id=sitio.sitio_id, nombre="Publicadas Aislamiento", slug="pub-aislamiento")
    db_session.add(cat)
    db_session.commit()

    # 1. El USUARIO crea su propio borrador
    res_crear = client.post(
        "/api/v1/publicaciones",
        json={
            "sitio_id": sitio.sitio_id,
            "categoria_id": cat.categoria_id,
            "titulo": "Mi Borrador Como Usuario",
            "slug": "mi-borrador-como-usuario",
            "contenido": "<p>Contenido que yo redacté</p>"
        },
        headers=headers_usuario
    )
    assert res_crear.status_code == 201
    pub_id = res_crear.json()["publicacion_id"]

    # 2. Mientras es BORRADOR, el USUARIO puede verlo, previsualizarlo y editarlo
    assert client.get(f"/api/v1/publicaciones/{pub_id}", headers=headers_usuario).status_code == 200
    assert client.get(f"/api/v1/publicaciones/{pub_id}/previsualizacion", headers=headers_usuario).status_code == 200
    assert client.patch(
        f"/api/v1/publicaciones/{pub_id}",
        json={"resumen": "Resumen borrador"},
        headers=headers_usuario
    ).status_code == 200

    # 3. El ADMINISTRADOR publica el borrador del usuario
    res_publicar = client.post(f"/api/v1/publicaciones/{pub_id}/publicar", headers=headers_admin)
    assert res_publicar.status_code == 200
    assert res_publicar.json()["estado"] == "PUBLICADA"

    # 4. Inmediatamente después de publicado, el USUARIO pierde acceso:
    # A. Consulta de detalle -> 404 NO_ENCONTRADO
    res_get_post_pub = client.get(f"/api/v1/publicaciones/{pub_id}", headers=headers_usuario)
    assert res_get_post_pub.status_code == 404
    assert res_get_post_pub.json()["error"]["codigo"] == "NO_ENCONTRADO"

    # B. Intento de edición (PATCH) -> 404 NO_ENCONTRADO
    res_patch_post_pub = client.patch(
        f"/api/v1/publicaciones/{pub_id}",
        json={"titulo": "Intento de Edición Sobre Publicada"},
        headers=headers_usuario
    )
    assert res_patch_post_pub.status_code == 404
    assert res_patch_post_pub.json()["error"]["codigo"] == "NO_ENCONTRADO"

    # C. Previsualización -> 404 NO_ENCONTRADO
    res_prev_post_pub = client.get(f"/api/v1/publicaciones/{pub_id}/previsualizacion", headers=headers_usuario)
    assert res_prev_post_pub.status_code == 404
    assert res_prev_post_pub.json()["error"]["codigo"] == "NO_ENCONTRADO"

    # D. Listado de publicaciones del USUARIO: la publicación ya no figura
    res_list_usr = client.get("/api/v1/publicaciones", headers=headers_usuario)
    assert res_list_usr.status_code == 200
    ids_en_lista_usr = [p["publicacion_id"] for p in res_list_usr.json()]
    assert pub_id not in ids_en_lista_usr
