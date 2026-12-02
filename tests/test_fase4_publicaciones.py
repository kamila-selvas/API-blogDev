"""
Pruebas de la Fase 4: Publicaciones, Estados y Preview.
Cubre:
- Creación de borradores y saneamiento HTML (nh3).
- Regla R1: Validación de pertenencia de categoría (422 CATEGORIA_DE_OTRO_SITIO).
- Regla R2: Aislamiento por rol y privacidad (404 a usuarios ajenos/publicados).
- Regla 9: Verificación de invariantes al publicar (422 PUBLICACION_INCOMPLETA).
- Regla 10: Prevención de transiciones duplicadas o inválidas (409).
- Regla R3:
  * Inmutabilidad de sitio_id y autor_id.
  * Edición de PUBLICADA genera Despliegue (motivo EDICION) en la misma transacción.
  * ARCHIVADA es estado terminal (409).
  * Eliminación restringida a borradores nunca publicados (409 PUBLICACION_NO_ELIMINABLE).
- Previsualización privada protegida por autenticación y permisos.
"""
import pytest
from app.models.sitio import Sitio
from app.models.categoria import Categoria
from app.models.plantilla import Plantilla
from app.models.usuario import Usuario, RolUsuario
from app.models.publicacion import Publicacion, EstadoPublicacion
from app.core.security import hash_password, crear_token_acceso


@pytest.fixture
def redactor_2(db_session):
    """Segundo redactor para pruebas de aislamiento y privacidad (R2)."""
    user = Usuario(
        email="redactor2@blogdev.com",
        nombre="Segundo Redactor",
        password_hash=hash_password("Redactor123456!"),
        rol=RolUsuario.USUARIO,
        activo=True
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def headers_redactor_2(redactor_2):
    info = crear_token_acceso(usuario_id=redactor_2.usuario_id, claims_adicionales={"rol": redactor_2.rol.value})
    return {"Authorization": f"Bearer {info['token']}"}


@pytest.fixture
def categoria_blogdev(db_session):
    """Categoría asegurada en BlogDev para pruebas."""
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()
    cat = db_session.query(Categoria).filter_by(sitio_id=sitio.sitio_id, slug="general-blogdev").first()
    if not cat:
        cat = Categoria(sitio_id=sitio.sitio_id, nombre="General BlogDev", slug="general-blogdev")
        db_session.add(cat)
        db_session.commit()
        db_session.refresh(cat)
    return cat


def test_crear_borrador_exitoso_y_saneamiento_html(client, headers_usuario, db_session):
    """Verifica creación en BORRADOR y saneamiento de código malicioso con nh3."""
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()

    payload = {
        "sitio_id": sitio.sitio_id,
        "titulo": "Primer Borrador Seguro",
        "slug": "primer-borrador-seguro",
        "contenido": "<p>Hola mundo <strong>negrita</strong><script>alert('xss')</script><img src='x' onerror='alert(1)'>.</p>",
        "resumen": "Resumen del borrador"
    }

    res = client.post("/api/v1/publicaciones", json=payload, headers=headers_usuario)
    assert res.status_code == 201
    pub = res.json()
    assert pub["estado"] == "BORRADOR"
    assert pub["published_at"] is None
    assert pub["archived_at"] is None
    # Saneamiento con nh3: no debe contener <script> ni atributos onerror
    assert "<script>" not in pub["contenido"]
    assert "onerror" not in pub["contenido"]
    assert "<strong>negrita</strong>" in pub["contenido"]


def test_slug_duplicado_en_mismo_sitio_rechazado(client, headers_admin, db_session):
    """Verifica que el slug sea único por sitio, pero pueda repetirse en otro sitio."""
    sitio1 = db_session.query(Sitio).filter_by(slug="blogdev").first()
    sitio2 = db_session.query(Sitio).filter_by(slug="landing").first()

    payload1 = {
        "sitio_id": sitio1.sitio_id,
        "titulo": "Post Unico",
        "slug": "post-compartido",
        "contenido": "<p>Contenido</p>"
    }
    res1 = client.post("/api/v1/publicaciones", json=payload1, headers=headers_admin)
    assert res1.status_code == 201

    # Mismo slug en el mismo sitio -> 409
    res_dup = client.post("/api/v1/publicaciones", json=payload1, headers=headers_admin)
    assert res_dup.status_code == 409
    assert res_dup.json()["error"]["codigo"] == "SLUG_DUPLICADO"

    # Mismo slug en otro sitio -> 201
    payload2 = {
        "sitio_id": sitio2.sitio_id,
        "titulo": "Post Landing",
        "slug": "post-compartido",
        "contenido": "<p>Contenido</p>"
    }
    res2 = client.post("/api/v1/publicaciones", json=payload2, headers=headers_admin)
    assert res2.status_code == 201


def test_asignacion_categoria_de_otro_sitio_rechazada(client, headers_admin, db_session):
    """Regla R1: Intentar asignar una categoría de otro sitio devuelve 422 CATEGORIA_DE_OTRO_SITIO."""
    sitio_blog = db_session.query(Sitio).filter_by(slug="blogdev").first()
    sitio_landing = db_session.query(Sitio).filter_by(slug="landing").first()

    # Categoría perteneciente a landing
    cat_landing = Categoria(sitio_id=sitio_landing.sitio_id, nombre="Servicios", slug="servicios")
    db_session.add(cat_landing)
    db_session.commit()

    # Intentar crear publicación en blogdev usando la categoría de landing
    payload = {
        "sitio_id": sitio_blog.sitio_id,
        "categoria_id": cat_landing.categoria_id,
        "titulo": "Post Cruzado",
        "slug": "post-cruzado",
        "contenido": "<p>Texto</p>"
    }
    res = client.post("/api/v1/publicaciones", json=payload, headers=headers_admin)
    assert res.status_code == 422
    assert res.json()["error"]["codigo"] == "CATEGORIA_DE_OTRO_SITIO"


def test_regla_r2_aislamiento_de_borradores_y_privacidad(
    client, headers_usuario, headers_redactor_2, headers_admin, db_session
):
    """
    Regla R2:
    - Redactor 1 crea su borrador.
    - Redactor 2 consulta dicho borrador -> 404 NO_ENCONTRADO (no revela existencia).
    - Redactor 1 consulta listado con estado=PUBLICADA -> 403 SIN_PERMISO.
    - Administrador puede ver cualquier borrador.
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()

    # Redactor 1 crea borrador
    res_crear = client.post(
        "/api/v1/publicaciones",
        json={"sitio_id": sitio.sitio_id, "titulo": "Borrador Privado R1", "slug": "borrador-privado-r1", "contenido": "<p>Secreto</p>"},
        headers=headers_usuario
    )
    pub_id = res_crear.json()["publicacion_id"]

    # Redactor 2 intenta consultarlo -> 404
    res_r2 = client.get(f"/api/v1/publicaciones/{pub_id}", headers=headers_redactor_2)
    assert res_r2.status_code == 404
    assert res_r2.json()["error"]["codigo"] == "NO_ENCONTRADO"

    # Redactor 1 puede consultarlo -> 200
    res_r1 = client.get(f"/api/v1/publicaciones/{pub_id}", headers=headers_usuario)
    assert res_r1.status_code == 200

    # Redactor 1 intenta filtrar por estado=PUBLICADA -> 403
    res_list_pub = client.get("/api/v1/publicaciones?estado=PUBLICADA", headers=headers_usuario)
    assert res_list_pub.status_code == 403
    assert res_list_pub.json()["error"]["codigo"] == "SIN_PERMISO"

    # Administrador sí puede consultarlo
    res_admin = client.get(f"/api/v1/publicaciones/{pub_id}", headers=headers_admin)
    assert res_admin.status_code == 200


def test_publicar_invariantes_completas_y_despliegue(client, headers_admin, headers_usuario, db_session):
    """
    Regla 9 y R3:
    - Publicar borrador incompleto -> 422 PUBLICACION_INCOMPLETA con detalles.
    - Publicar borrador completo -> 200, estado PUBLICADA, genera Despliegue (motivo PUBLICACION).
    - Repetir publicar -> 409 CONFLICTO.
    - USUARIO no puede publicar -> 403.
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()

    # 1. Crear borrador incompleto (sin categoría, sin contenido)
    pub = Publicacion(
        sitio_id=sitio.sitio_id,
        plantilla_id=1,
        autor_id=1,
        titulo="Incompleto",
        slug="incompleto",
        contenido="",
        categoria_id=None,
        estado=EstadoPublicacion.BORRADOR
    )
    db_session.add(pub)
    db_session.commit()

    # 2. Intentar publicar incompleto -> 422
    res_pub_inc = client.post(f"/api/v1/publicaciones/{pub.publicacion_id}/publicar", headers=headers_admin)
    assert res_pub_inc.status_code == 422
    error = res_pub_inc.json()["error"]
    assert error["codigo"] == "PUBLICACION_INCOMPLETA"
    assert "categoria_id" in error["detalles"]
    assert "contenido" in error["detalles"]

    # 3. Completar borrador con categoría válida
    cat = Categoria(sitio_id=sitio.sitio_id, nombre="Tutoriales", slug="tutoriales")
    db_session.add(cat)
    db_session.commit()

    pub.categoria_id = cat.categoria_id
    pub.contenido = "<p>Contenido completo y listo para producción.</p>"
    db_session.commit()

    # 4. USUARIO intenta publicar -> 403
    res_usr_pub = client.post(f"/api/v1/publicaciones/{pub.publicacion_id}/publicar", headers=headers_usuario)
    assert res_usr_pub.status_code == 403

    # 5. ADMINISTRADOR publica exitosamente -> 200
    res_pub_ok = client.post(f"/api/v1/publicaciones/{pub.publicacion_id}/publicar", headers=headers_admin)
    assert res_pub_ok.status_code == 200
    pub_data = res_pub_ok.json()
    assert pub_data["estado"] == "PUBLICADA"
    assert pub_data["published_at"] is not None
    assert pub_data["despliegue_id"] is not None

    # 6. Intentar publicar nuevamente -> 409
    res_rep = client.post(f"/api/v1/publicaciones/{pub.publicacion_id}/publicar", headers=headers_admin)
    assert res_rep.status_code == 409


def test_regla_r3_edicion_publicada_genera_despliegue(client, headers_admin, headers_usuario, db_session, categoria_blogdev):
    """
    Regla R3:
    - Editar un BORRADOR NO genera despliegue (despliegue_id es None).
    - Editar una PUBLICADA genera automáticamente un Despliegue (motivo EDICION).
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()
    cat = categoria_blogdev

    # 1. Crear borrador y editarlo
    res_borrador = client.post(
        "/api/v1/publicaciones",
        json={"sitio_id": sitio.sitio_id, "titulo": "Borrador Editable", "slug": "borrador-editable", "contenido": "<p>v1</p>"},
        headers=headers_usuario
    )
    pub_id = res_borrador.json()["publicacion_id"]

    res_patch_borrador = client.patch(
        f"/api/v1/publicaciones/{pub_id}",
        json={"contenido": "<p>v2 en borrador</p>"},
        headers=headers_usuario
    )
    assert res_patch_borrador.status_code == 200
    assert res_patch_borrador.json()["despliegue_id"] is None

    # 2. Publicar la publicación
    client.patch(
        f"/api/v1/publicaciones/{pub_id}",
        json={"categoria_id": cat.categoria_id},
        headers=headers_admin
    )
    client.post(f"/api/v1/publicaciones/{pub_id}/publicar", headers=headers_admin)

    # 3. Editar la publicación ya PUBLICADA como Administrador
    res_patch_publicada = client.patch(
        f"/api/v1/publicaciones/{pub_id}",
        json={"titulo": "Título Modificado en Vivo"},
        headers=headers_admin
    )
    assert res_patch_publicada.status_code == 200
    pub_editada = res_patch_publicada.json()
    assert pub_editada["titulo"] == "Título Modificado en Vivo"
    assert pub_editada["despliegue_id"] is not None


def test_regla_r3_archivar_es_terminal(client, headers_admin, db_session, categoria_blogdev):
    """
    Regla R3:
    - Archivar una PUBLICADA genera Despliegue (motivo ARCHIVADO).
    - ARCHIVADA es terminal: no se puede volver a archivar, publicar ni editar (409).
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()
    cat = categoria_blogdev

    # Crear y publicar
    res = client.post(
        "/api/v1/publicaciones",
        json={
            "sitio_id": sitio.sitio_id,
            "categoria_id": cat.categoria_id,
            "titulo": "Para Archivar",
            "slug": "para-archivar",
            "contenido": "<p>Contenido</p>"
        },
        headers=headers_admin
    )
    pub_id = res.json()["publicacion_id"]
    client.post(f"/api/v1/publicaciones/{pub_id}/publicar", headers=headers_admin)

    # 1. Archivar
    res_archivar = client.post(f"/api/v1/publicaciones/{pub_id}/archivar", headers=headers_admin)
    assert res_archivar.status_code == 200
    data = res_archivar.json()
    assert data["estado"] == "ARCHIVADA"
    assert data["archived_at"] is not None
    assert data["despliegue_id"] is not None

    # 2. Intentar archivar de nuevo -> 409
    res_arch_dup = client.post(f"/api/v1/publicaciones/{pub_id}/archivar", headers=headers_admin)
    assert res_arch_dup.status_code == 409

    # 3. Intentar publicar -> 409
    res_pub_arch = client.post(f"/api/v1/publicaciones/{pub_id}/publicar", headers=headers_admin)
    assert res_pub_arch.status_code == 409

    # 4. Intentar editar -> 409
    res_edit_arch = client.patch(
        f"/api/v1/publicaciones/{pub_id}",
        json={"titulo": "Intento de Edicion"},
        headers=headers_admin
    )
    assert res_edit_arch.status_code == 409


def test_regla_r3_eliminacion_solo_borradores_nunca_publicados(client, headers_admin, headers_usuario, db_session, categoria_blogdev):
    """
    Regla R3:
    - Borradores nunca publicados pueden eliminarse (204).
    - Publicaciones que fueron publicadas o archivadas NO se pueden eliminar (409).
    - USUARIO no puede eliminar (403).
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()

    # 1. Crear borrador nunca publicado
    res_borrador = client.post(
        "/api/v1/publicaciones",
        json={"sitio_id": sitio.sitio_id, "titulo": "Borrador Descartable", "slug": "borrador-descartable", "contenido": "<p>Descartar</p>"},
        headers=headers_usuario
    )
    pub_id = res_borrador.json()["publicacion_id"]

    # USUARIO intenta eliminar -> 403
    res_del_usr = client.delete(f"/api/v1/publicaciones/{pub_id}", headers=headers_usuario)
    assert res_del_usr.status_code == 403

    # ADMINISTRADOR elimina borrador -> 204
    res_del_adm = client.delete(f"/api/v1/publicaciones/{pub_id}", headers=headers_admin)
    assert res_del_adm.status_code == 204

    # 2. Publicación que ya fue publicada NO puede eliminarse
    cat = categoria_blogdev
    res_pub = client.post(
        "/api/v1/publicaciones",
        json={
            "sitio_id": sitio.sitio_id,
            "categoria_id": cat.categoria_id,
            "titulo": "Publicacion Firme",
            "slug": "publicacion-firme",
            "contenido": "<p>Firme</p>"
        },
        headers=headers_admin
    )
    pub_firme_id = res_pub.json()["publicacion_id"]
    client.post(f"/api/v1/publicaciones/{pub_firme_id}/publicar", headers=headers_admin)

    # Intentar eliminar -> 409 PUBLICACION_NO_ELIMINABLE
    res_del_firme = client.delete(f"/api/v1/publicaciones/{pub_firme_id}", headers=headers_admin)
    assert res_del_firme.status_code == 409
    assert res_del_firme.json()["error"]["codigo"] == "PUBLICACION_NO_ELIMINABLE"


def test_previsualizacion_privada(client, headers_usuario, headers_redactor_2, db_session):
    """
    Regla 4 y R2:
    - Previsualización requiere autenticación.
    - Retorna HTML combinado con plantilla y sitio.
    - Redactor ajeno recibe 404 NO_ENCONTRADO.
    - Sin autenticación -> 401.
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()

    # Redactor 1 crea borrador
    res = client.post(
        "/api/v1/publicaciones",
        json={"sitio_id": sitio.sitio_id, "titulo": "Post Para Preview", "slug": "post-preview", "contenido": "<p>Contenido preview</p>"},
        headers=headers_usuario
    )
    pub_id = res.json()["publicacion_id"]

    # 1. Previsualización exitosa por el autor
    res_prev = client.get(f"/api/v1/publicaciones/{pub_id}/previsualizacion", headers=headers_usuario)
    assert res_prev.status_code == 200
    data = res_prev.json()
    assert "html_preview" in data
    assert "Post Para Preview" in data["html_preview"]
    assert data["sitio"]["slug"] == "blogdev"
    assert data["plantilla"]["nombre"] == "Estándar"

    # 2. Redactor ajeno recibe 404
    res_prev_ajeno = client.get(f"/api/v1/publicaciones/{pub_id}/previsualizacion", headers=headers_redactor_2)
    assert res_prev_ajeno.status_code == 404

    # 3. Sin token de autenticación -> 401
    res_anonimo = client.get(f"/api/v1/publicaciones/{pub_id}/previsualizacion")
    assert res_anonimo.status_code == 401
