"""
Pruebas de la Fase 5: Exportación, Despliegues y Clientes de Integración (API 2 y API 3).
Cubre:
- Autenticación inter-servicios con X-Service-Key para exportación y callbacks.
- Regla base 3: La exportación contiene ÚNICAMENTE publicaciones en estado PUBLICADA.
- Control de roles en despliegues manuales (202 Accepted, solo Administrador).
- Manejo de callbacks de API 2 con idempotencia (200) y detección de conflictos (409).
- Regla 11: Si API 2 falla, la publicación no se revierte (despliegue queda FALLIDO).
- Regla 8: Métricas de analítica (API 3) sin inventar números; devuelve nulos con mensaje claro.
"""
from unittest.mock import patch
import pytest
from app.core.config import settings
from app.models.sitio import Sitio
from app.models.categoria import Categoria
from app.models.plantilla import Plantilla
from app.models.publicacion import Publicacion, EstadoPublicacion
from app.models.despliegue import Despliegue, MotivoDespliegue, EstadoDespliegue
from app.models.base import obtener_ahora_utc


@pytest.fixture
def headers_service():
    """Cabecera HTTP de servicio con la clave configurada."""
    return {"X-Service-Key": settings.SERVICE_KEY}


def test_exportacion_requiere_service_key(client, headers_service, db_session):
    """Verifica autenticación estricta con X-Service-Key en endpoint de exportación."""
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()

    # 1. Petición sin cabecera -> 401
    res_sin_key = client.get(f"/api/v1/exportacion/sitios/{sitio.sitio_id}")
    assert res_sin_key.status_code == 401
    assert res_sin_key.json()["error"]["codigo"] == "NO_AUTENTICADO"

    # 2. Petición con cabecera incorrecta -> 401
    res_key_invalida = client.get(
        f"/api/v1/exportacion/sitios/{sitio.sitio_id}",
        headers={"X-Service-Key": "clave-erronea-123"}
    )
    assert res_key_invalida.status_code == 401
    assert res_key_invalida.json()["error"]["codigo"] == "NO_AUTENTICADO"

    # 3. Petición con cabecera correcta -> 200
    res_ok = client.get(f"/api/v1/exportacion/sitios/{sitio.sitio_id}", headers=headers_service)
    assert res_ok.status_code == 200


def test_exportacion_filtra_estrictamente_publicadas(client, headers_service, db_session):
    """
    Regla base 3:
    La exportación para API 2 contiene ÚNICAMENTE publicaciones en estado PUBLICADA.
    Los borradores y las archivadas se excluyen estrictamente.
    """
    sitio = db_session.query(Sitio).filter_by(slug="landing").first()
    plantilla = db_session.query(Plantilla).first()

    # Crear categoría
    cat = Categoria(sitio_id=sitio.sitio_id, nombre="Servicios", slug="servicios")
    db_session.add(cat)
    db_session.commit()
    db_session.refresh(cat)

    ahora = obtener_ahora_utc()

    # Post 1: BORRADOR
    p_borrador = Publicacion(
        sitio_id=sitio.sitio_id,
        categoria_id=cat.categoria_id,
        plantilla_id=plantilla.plantilla_id,
        autor_id=1,
        titulo="Post en Borrador",
        slug="post-en-borrador",
        contenido="<p>Borrador</p>",
        estado=EstadoPublicacion.BORRADOR
    )
    # Post 2: PUBLICADA
    p_publicada = Publicacion(
        sitio_id=sitio.sitio_id,
        categoria_id=cat.categoria_id,
        plantilla_id=plantilla.plantilla_id,
        autor_id=1,
        titulo="Post Publicado Oficial",
        slug="post-publicado-oficial",
        contenido="<p>Publicada</p>",
        estado=EstadoPublicacion.PUBLICADA,
        published_at=ahora
    )
    # Post 3: ARCHIVADA
    p_archivada = Publicacion(
        sitio_id=sitio.sitio_id,
        categoria_id=cat.categoria_id,
        plantilla_id=plantilla.plantilla_id,
        autor_id=1,
        titulo="Post Archivado Antiguo",
        slug="post-archivado-antiguo",
        contenido="<p>Archivada</p>",
        estado=EstadoPublicacion.ARCHIVADA,
        published_at=ahora,
        archived_at=ahora
    )

    db_session.add_all([p_borrador, p_publicada, p_archivada])
    db_session.commit()

    # Consultar exportación
    res = client.get(f"/api/v1/exportacion/sitios/{sitio.sitio_id}", headers=headers_service)
    assert res.status_code == 200
    data = res.json()

    assert data["sitio"]["slug"] == "landing"
    assert data["plantilla"]["nombre"] == "Estándar"

    publicaciones_exportadas = data["publicaciones"]
    assert len(publicaciones_exportadas) == 1
    assert publicaciones_exportadas[0]["slug"] == "post-publicado-oficial"
    assert publicaciones_exportadas[0]["estado"] == "PUBLICADA"

    # Verificar que los slugs de borrador y archivada NO están en la exportación
    slugs_exportados = [p["slug"] for p in publicaciones_exportadas]
    assert "post-en-borrador" not in slugs_exportados
    assert "post-archivado-antiguo" not in slugs_exportados


def test_solicitar_despliegue_manual_y_permisos(client, headers_admin, headers_usuario, db_session):
    """
    Verifica que:
    - USUARIO no puede solicitar despliegue manual (403 SIN_PERMISO).
    - ADMINISTRADOR solicita despliegue manual con respuesta 202 Accepted.
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()

    # 1. USUARIO intenta desplegar -> 403
    res_usr = client.post(f"/api/v1/sitios/{sitio.sitio_id}/despliegues", headers=headers_usuario)
    assert res_usr.status_code == 403
    assert res_usr.json()["error"]["codigo"] == "SIN_PERMISO"

    # 2. ADMINISTRADOR solicita despliegue (mockeando llamada externa a API 2)
    with patch("app.integrations.api2_client.API2Client.solicitar_generacion", return_value=(True, None)):
        res_adm = client.post(f"/api/v1/sitios/{sitio.sitio_id}/despliegues", headers=headers_admin)
        assert res_adm.status_code == 202
        data = res_adm.json()
        assert data["motivo"] == "MANUAL"
        assert data["estado"] == "SOLICITADO"
        assert data["sitio_id"] == sitio.sitio_id


def test_callback_despliegue_idempotencia_y_conflicto(client, headers_service, headers_admin, db_session):
    """
    Prueba el callback de resultado de API 2 (/despliegues/{id}/resultado):
    - Requiere X-Service-Key (401 si no está).
    - Transición a COMPLETADO -> 200.
    - Llamada repetida idéntica (Idempotencia) -> 200 sin error.
    - Llamada contradictoria posterior (FALLIDO sobre un despliegue ya COMPLETADO) -> 409 CONFLICTO.
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()

    # Crear un despliegue en estado SOLICITADO
    despliegue = Despliegue(
        sitio_id=sitio.sitio_id,
        motivo=MotivoDespliegue.MANUAL,
        solicitado_por=1,
        estado=EstadoDespliegue.SOLICITADO
    )
    db_session.add(despliegue)
    db_session.commit()
    db_session.refresh(despliegue)
    dep_id = despliegue.despliegue_id

    # 1. Sin Service Key -> 401
    res_sin_key = client.post(f"/api/v1/despliegues/{dep_id}/resultado", json={"estado": "COMPLETADO"})
    assert res_sin_key.status_code == 401

    # 2. Primer callback exitoso -> 200 COMPLETADO
    payload_ok = {
        "estado": "COMPLETADO",
        "url_resultado": "https://blogdev-test.vercel.app"
    }
    res_callback_1 = client.post(
        f"/api/v1/despliegues/{dep_id}/resultado",
        json=payload_ok,
        headers=headers_service
    )
    assert res_callback_1.status_code == 200
    data1 = res_callback_1.json()
    assert data1["estado"] == "COMPLETADO"
    assert data1["url_resultado"] == "https://blogdev-test.vercel.app"
    assert data1["finished_at"] is not None

    # 3. Llamada duplicada idéntica (IDEMPOTENCIA) -> 200 sin cambios
    res_idempotente = client.post(
        f"/api/v1/despliegues/{dep_id}/resultado",
        json=payload_ok,
        headers=headers_service
    )
    assert res_idempotente.status_code == 200
    assert res_idempotente.json()["estado"] == "COMPLETADO"

    # 4. Llamada contradictoria (intentar reportar FALLIDO sobre uno COMPLETADO) -> 409 CONFLICTO
    payload_conflicto = {
        "estado": "FALLIDO",
        "detalle_error": "Fallo tardío"
    }
    res_conflicto = client.post(
        f"/api/v1/despliegues/{dep_id}/resultado",
        json=payload_conflicto,
        headers=headers_service
    )
    assert res_conflicto.status_code == 409
    assert res_conflicto.json()["error"]["codigo"] == "CONFLICTO"


def test_despliegue_falla_api2_no_revierte_publicacion(client, headers_admin, db_session):
    """
    Regla 11:
    Si la API 2 falla al compilar/desplegar, la publicación NO se revierte:
    la publicación queda en estado PUBLICADA y el despliegue queda en FALLIDO.
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()
    cat = Categoria(sitio_id=sitio.sitio_id, nombre="Infra", slug="infra")
    db_session.add(cat)
    db_session.commit()

    # 1. Crear y publicar un post
    res_crear = client.post(
        "/api/v1/publicaciones",
        json={
            "sitio_id": sitio.sitio_id,
            "categoria_id": cat.categoria_id,
            "titulo": "Post con Fallo en API 2",
            "slug": "post-fallo-api2",
            "contenido": "<p>Contenido</p>"
        },
        headers=headers_admin
    )
    pub_id = res_crear.json()["publicacion_id"]

    with patch("app.integrations.api2_client.API2Client.solicitar_generacion", return_value=(True, None)):
        res_pub = client.post(f"/api/v1/publicaciones/{pub_id}/publicar", headers=headers_admin)
        assert res_pub.status_code == 200
        assert res_pub.json()["estado"] == "PUBLICADA"
        dep_id = res_pub.json()["despliegue_id"]

    # 2. Simular que API 2 reporta un fallo de compilación mediante su callback
    payload_fallo = {
        "estado": "FALLIDO",
        "detalle_error": "Error al generar Astro SSG: SyntaxError en componente"
    }
    res_cb = client.post(
        f"/api/v1/despliegues/{dep_id}/resultado",
        json=payload_fallo,
        headers={"X-Service-Key": settings.SERVICE_KEY}
    )
    assert res_cb.status_code == 200
    assert res_cb.json()["estado"] == "FALLIDO"
    assert "SyntaxError" in res_cb.json()["detalle_error"]

    # 3. Verificar que la publicación NO fue revertida (sigue PUBLICADA)
    res_pub_verif = client.get(f"/api/v1/publicaciones/{pub_id}", headers=headers_admin)
    assert res_pub_verif.status_code == 200
    assert res_pub_verif.json()["estado"] == "PUBLICADA"


def test_metricas_regla_8_sin_datos_falsos(client, headers_admin, headers_usuario, db_session):
    """
    Regla 8:
    Las métricas corresponden al sitio seleccionado y no se inventan:
    si no hay datos reales, devuelve valores nulos con un mensaje claro, nunca números falsos.
    USUARIO no tiene permiso para consultar métricas (403).
    """
    sitio = db_session.query(Sitio).filter_by(slug="blogdev").first()

    # 1. USUARIO intenta consultar métricas -> 403
    res_usr = client.get(f"/api/v1/sitios/{sitio.sitio_id}/metricas", headers=headers_usuario)
    assert res_usr.status_code == 403
    assert res_usr.json()["error"]["codigo"] == "SIN_PERMISO"

    # 2. ADMINISTRADOR consulta cuando API 3 no tiene datos reales (retorna null con mensaje)
    with patch(
        "app.integrations.api3_client.API3Client.consultar_metricas",
        return_value=(True, "No se registran métricas para este sitio en el rango de fechas seleccionado.", None)
    ):
        res_adm = client.get(f"/api/v1/sitios/{sitio.sitio_id}/metricas", headers=headers_admin)
        assert res_adm.status_code == 200
        data = res_adm.json()
        assert data["sitio_id"] == sitio.sitio_id
        assert data["disponible"] is True
        assert data["datos"] is None
        assert "No se registran métricas" in data["mensaje"]

    # 3. ADMINISTRADOR consulta cuando API 3 devuelve métricas reales
    datos_mock = {
        "visitas_totales": 1250,
        "usuarios_unicos": 980,
        "paginas_vistas": 3400,
        "tiempo_promedio_segundos": 145.5,
        "tasa_rebote": 0.42,
        "fuente_trafico_principal": "google",
        "search_console": {
            "impresiones": 15000,
            "clics": 850,
            "ctr": 0.056,
            "posicion_media": 8.3
        }
    }
    with patch(
        "app.integrations.api3_client.API3Client.consultar_metricas",
        return_value=(True, "Métricas obtenidas correctamente.", datos_mock)
    ):
        res_con_datos = client.get(f"/api/v1/sitios/{sitio.sitio_id}/metricas", headers=headers_admin)
        assert res_con_datos.status_code == 200
        data_real = res_con_datos.json()
        assert data_real["disponible"] is True
        assert data_real["datos"]["visitas_totales"] == 1250
        assert data_real["datos"]["search_console"]["clics"] == 850
