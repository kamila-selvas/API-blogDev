"""
Pruebas de la Fase 3: Sitios, Categorías (Regla R1) y Plantilla Estándar.
Verifica:
- CRUD de Sitios y restricciones de rol (R2).
- Regla R1 de Categorías:
  * Pertenencia a un sitio e inmutabilidad de sitio_id.
  * Unicidad de nombre por sitio (sin distinguir mayúsculas ni espacios sobrantes).
  * Posibilidad de existir el mismo nombre de categoría en sitios distintos.
  * Unicidad de slug por sitio.
  * Bloqueo de eliminación si tiene publicaciones asociadas (409 CATEGORIA_CON_PUBLICACIONES).
- Plantilla «Estándar»: lectura accesible para usuarios y administradores.
"""
import pytest
from app.models.sitio import Sitio
from app.models.categoria import Categoria
from app.models.publicacion import Publicacion, EstadoPublicacion
from app.models.plantilla import Plantilla


def test_sitios_crud_administrador(client, headers_admin):
    """Verifica creación, consulta, listado y actualización de sitios por Administrador."""
    # 1. Crear nuevo sitio
    payload_crear = {
        "nombre": "Sitio Corporativo Test",
        "slug": "sitio-corp",
        "url_destino": "https://corp.test.com",
        "configuracion": {"tema": "dark", "idioma": "es"}
    }
    res_crear = client.post("/api/v1/sitios", json=payload_crear, headers=headers_admin)
    assert res_crear.status_code == 201
    sitio = res_crear.json()
    assert sitio["nombre"] == "Sitio Corporativo Test"
    assert sitio["slug"] == "sitio-corp"
    assert sitio["url_destino"] == "https://corp.test.com"
    assert sitio["configuracion"]["tema"] == "dark"
    sitio_id = sitio["sitio_id"]

    # 2. Consultar por ID
    res_get = client.get(f"/api/v1/sitios/{sitio_id}", headers=headers_admin)
    assert res_get.status_code == 200
    assert res_get.json()["sitio_id"] == sitio_id

    # 3. Actualizar sitio
    payload_update = {
        "nombre": "Sitio Corporativo Actualizado",
        "url_destino": "https://corp-nuevo.test.com"
    }
    res_patch = client.patch(f"/api/v1/sitios/{sitio_id}", json=payload_update, headers=headers_admin)
    assert res_patch.status_code == 200
    assert res_patch.json()["nombre"] == "Sitio Corporativo Actualizado"
    assert res_patch.json()["url_destino"] == "https://corp-nuevo.test.com"

    # 4. Listar sitios
    res_list = client.get("/api/v1/sitios", headers=headers_admin)
    assert res_list.status_code == 200
    slugs = [s["slug"] for s in res_list.json()]
    assert "sitio-corp" in slugs


def test_sitios_slug_duplicado_rechazado(client, headers_admin):
    """Verifica que el slug del sitio sea único a nivel global (409 CONFLICT)."""
    payload = {
        "nombre": "Otro BlogDev",
        "slug": "blogdev",  # Ya existe en el seed inicial
        "url_destino": "https://duplicado.com"
    }
    res = client.post("/api/v1/sitios", json=payload, headers=headers_admin)
    assert res.status_code == 409
    error = res.json()["error"]
    assert error["codigo"] == "SLUG_DUPLICADO"


def test_sitios_permisos_usuario(client, headers_usuario):
    """Verifica que USUARIO puede consultar sitios pero no crearlos ni modificarlos (R2)."""
    # 1. Puede listar
    res_list = client.get("/api/v1/sitios", headers=headers_usuario)
    assert res_list.status_code == 200
    assert len(res_list.json()) >= 2

    # 2. Puede consultar detalle
    sitio_id = res_list.json()[0]["sitio_id"]
    res_get = client.get(f"/api/v1/sitios/{sitio_id}", headers=headers_usuario)
    assert res_get.status_code == 200

    # 3. NO puede crear sitio (403)
    res_post = client.post(
        "/api/v1/sitios",
        json={"nombre": "Ilegal", "slug": "ilegal"},
        headers=headers_usuario
    )
    assert res_post.status_code == 403
    assert res_post.json()["error"]["codigo"] == "SIN_PERMISO"

    # 4. NO puede actualizar sitio (403)
    res_patch = client.patch(
        f"/api/v1/sitios/{sitio_id}",
        json={"nombre": "Hack"},
        headers=headers_usuario
    )
    assert res_patch.status_code == 403
    assert res_patch.json()["error"]["codigo"] == "SIN_PERMISO"


def test_categorias_r1_creacion_y_unicidad(client, headers_admin, db_session):
    """
    Regla R1:
    - Categoría pertenece a un sitio.
    - Nombre único por sitio (sin distinguir mayúsculas ni espacios: 409).
    - Mismo nombre SÍ puede existir en sitios distintos.
    - Slug único por sitio (409).
    """
    sitio_1 = db_session.query(Sitio).filter_by(slug="blogdev").first()
    sitio_2 = db_session.query(Sitio).filter_by(slug="landing").first()

    # 1. Crear categoría en sitio 1
    res1 = client.post(
        f"/api/v1/sitios/{sitio_1.sitio_id}/categorias",
        json={"nombre": "Backend Python", "slug": "backend-python"},
        headers=headers_admin
    )
    assert res1.status_code == 201
    cat1 = res1.json()
    assert cat1["nombre"] == "Backend Python"
    assert cat1["sitio_id"] == sitio_1.sitio_id

    # 2. R1: Nombre duplicado en el mismo sitio (diferentes mayúsculas y espacios sobrantes) -> 409
    res_dup_nombre = client.post(
        f"/api/v1/sitios/{sitio_1.sitio_id}/categorias",
        json={"nombre": "  backend python  ", "slug": "backend-python-2"},
        headers=headers_admin
    )
    assert res_dup_nombre.status_code == 409
    assert res_dup_nombre.json()["error"]["codigo"] == "CATEGORIA_NOMBRE_DUPLICADO"

    # 3. R1: Slug duplicado en el mismo sitio -> 409
    res_dup_slug = client.post(
        f"/api/v1/sitios/{sitio_1.sitio_id}/categorias",
        json={"nombre": "Python Avanzado", "slug": "backend-python"},
        headers=headers_admin
    )
    assert res_dup_slug.status_code == 409
    assert res_dup_slug.json()["error"]["codigo"] == "CATEGORIA_SLUG_DUPLICADO"

    # 4. R1: El MISMO nombre sí puede existir en otro sitio distinto
    res_otro_sitio = client.post(
        f"/api/v1/sitios/{sitio_2.sitio_id}/categorias",
        json={"nombre": "Backend Python", "slug": "backend-python"},
        headers=headers_admin
    )
    assert res_otro_sitio.status_code == 201
    assert res_otro_sitio.json()["sitio_id"] == sitio_2.sitio_id


def test_categorias_r1_inmutabilidad_sitio_y_actualizacion(client, headers_admin, db_session):
    """Regla R1: Actualización de categoría preserva inmutabilidad de sitio_id."""
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()
    res_crear = client.post(
        f"/api/v1/sitios/{sitio.sitio_id}/categorias",
        json={"nombre": "DevOps", "slug": "devops"},
        headers=headers_admin
    )
    assert res_crear.status_code == 201
    cat_id = res_crear.json()["categoria_id"]

    # Actualizar nombre y slug
    res_patch = client.patch(
        f"/api/v1/categorias/{cat_id}",
        json={"nombre": "Cloud & DevOps", "slug": "cloud-devops"},
        headers=headers_admin
    )
    assert res_patch.status_code == 200
    data = res_patch.json()
    assert data["nombre"] == "Cloud & DevOps"
    assert data["slug"] == "cloud-devops"
    assert data["sitio_id"] == sitio.sitio_id


def test_categorias_r1_eliminacion_con_publicaciones_bloqueada(client, headers_admin, db_session):
    """
    Regla R1: Una categoría con publicaciones no se puede eliminar (409 CATEGORIA_CON_PUBLICACIONES).
    Una categoría vacía sí puede eliminarse (204).
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()
    plantilla = db_session.query(Plantilla).first()

    # 1. Crear categoría para prueba
    res_cat = client.post(
        f"/api/v1/sitios/{sitio.sitio_id}/categorias",
        json={"nombre": "Bases de Datos", "slug": "bases-datos"},
        headers=headers_admin
    )
    cat_id = res_cat.json()["categoria_id"]

    # 2. Asociar una publicación a esta categoría
    pub = Publicacion(
        sitio_id=sitio.sitio_id,
        categoria_id=cat_id,
        plantilla_id=plantilla.plantilla_id,
        autor_id=1,
        titulo="Post de BD",
        slug="post-de-bd",
        contenido="<p>Contenido</p>",
        estado=EstadoPublicacion.BORRADOR
    )
    db_session.add(pub)
    db_session.commit()

    # 3. Intentar eliminar categoría con publicaciones -> 409
    res_del_bloqueado = client.delete(f"/api/v1/categorias/{cat_id}", headers=headers_admin)
    assert res_del_bloqueado.status_code == 409
    assert res_del_bloqueado.json()["error"]["codigo"] == "CATEGORIA_CON_PUBLICACIONES"

    # 4. Eliminar publicación y volver a intentar eliminar categoría -> 204
    db_session.delete(pub)
    db_session.commit()

    res_del_ok = client.delete(f"/api/v1/categorias/{cat_id}", headers=headers_admin)
    assert res_del_ok.status_code == 204

    # 5. Verificar que ya no existe
    res_del_repetido = client.delete(f"/api/v1/categorias/{cat_id}", headers=headers_admin)
    assert res_del_repetido.status_code == 404


def test_categorias_permisos_usuario(client, headers_usuario, db_session):
    """Verifica que USUARIO puede consultar categorías de un sitio pero no crear/editar/eliminar (R2)."""
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()

    # 1. Puede listar categorías
    res_list = client.get(f"/api/v1/sitios/{sitio.sitio_id}/categorias", headers=headers_usuario)
    assert res_list.status_code == 200

    # 2. NO puede crear categoría
    res_post = client.post(
        f"/api/v1/sitios/{sitio.sitio_id}/categorias",
        json={"nombre": "No Permitida", "slug": "no-permitida"},
        headers=headers_usuario
    )
    assert res_post.status_code == 403

    # 3. NO puede editar categoría
    res_patch = client.patch(
        "/api/v1/categorias/1",
        json={"nombre": "Modificada"},
        headers=headers_usuario
    )
    assert res_patch.status_code == 403

    # 4. NO puede eliminar categoría
    res_del = client.delete(
        "/api/v1/categorias/1",
        headers=headers_usuario
    )
    assert res_del.status_code == 403


def test_plantilla_estandar_solo_lectura(client, headers_usuario):
    """Verifica que la plantilla «Estándar» es accesible en modo solo lectura."""
    # 1. Listar plantillas
    res_list = client.get("/api/v1/plantillas", headers=headers_usuario)
    assert res_list.status_code == 200
    plantillas = res_list.json()
    assert len(plantillas) >= 1
    assert plantillas[0]["nombre"] == "Estándar"

    # 2. Consultar plantilla por ID
    plantilla_id = plantillas[0]["plantilla_id"]
    res_get = client.get(f"/api/v1/plantillas/{plantilla_id}", headers=headers_usuario)
    assert res_get.status_code == 200
    assert res_get.json()["nombre"] == "Estándar"

    # 3. Consultar plantilla inexistente -> 404
    res_404 = client.get("/api/v1/plantillas/9999", headers=headers_usuario)
    assert res_404.status_code == 404
    assert res_404.json()["error"]["codigo"] == "PLANTILLA_NO_ENCONTRADA"
