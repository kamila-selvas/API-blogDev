"""
Pruebas de la Fase 1: Esqueleto, Configuración, Modelos, Claves Foráneas y Checks de Coherencia.
Verifica:
1. Inicialización y activación de foreign keys en SQLite (PRAGMA foreign_keys=ON).
2. Sembrado de datos iniciales (Seed).
3. Restricción (a): Clave foránea compuesta (categoria_id, sitio_id) hacia categorias.
4. Restricción (b): CHECK de coherencia de estados en la tabla publicaciones.
5. Endpoint GET /health activo.
"""
from datetime import datetime, timezone
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.models.usuario import Usuario, RolUsuario
from app.models.sitio import Sitio
from app.models.categoria import Categoria
from app.models.plantilla import Plantilla
from app.models.publicacion import Publicacion, EstadoPublicacion


def test_seed_inicial_crea_registros_obligatorios(db_session):
    """Verifica que el seeder cree la plantilla Estándar, usuarios y sitios base."""
    # Verificar que SQLite tenga foreign keys activadas
    fk_check = db_session.execute(text("PRAGMA foreign_keys;")).scalar()
    assert fk_check == 1, "PRAGMA foreign_keys no está activado en SQLite"

    # 1. Plantilla Estándar
    plantilla = db_session.query(Plantilla).filter(Plantilla.nombre == "Estándar").first()
    assert plantilla is not None
    assert plantilla.nombre == "Estándar"

    # 2. Usuarios base
    admin = db_session.query(Usuario).filter(Usuario.rol == RolUsuario.ADMINISTRADOR).first()
    assert admin is not None
    assert admin.email == "admin@blogdev.com"
    assert admin.activo is True

    usuario = db_session.query(Usuario).filter(Usuario.rol == RolUsuario.USUARIO).first()
    assert usuario is not None
    assert usuario.email == "redactor@blogdev.com"

    # 3. Sitios iniciales
    sitios = db_session.query(Sitio).all()
    slugs = [s.slug for s in sitios]
    assert "blogdev" in slugs
    assert "landing" in slugs


def test_restriccion_clave_foranea_compuesta_categoria_sitio(db_session):
    """
    Restricción (a): La clave foránea compuesta (categoria_id, sitio_id)
    debe impedir en la base de datos asignar una categoría de otro sitio.
    """
    sitio_1 = db_session.query(Sitio).filter(Sitio.slug == "blogdev").first()
    sitio_2 = db_session.query(Sitio).filter(Sitio.slug == "landing").first()
    admin = db_session.query(Usuario).filter(Usuario.rol == RolUsuario.ADMINISTRADOR).first()
    plantilla = db_session.query(Plantilla).filter(Plantilla.nombre == "Estándar").first()

    # Creamos una categoría que pertenece EXCLUSIVAMENTE al sitio 2
    cat_sitio_2 = Categoria(
        sitio_id=sitio_2.sitio_id,
        nombre="Servicios Profesionales",
        slug="servicios-profesionales"
    )
    db_session.add(cat_sitio_2)
    db_session.commit()

    # Intentamos crear una publicación en el sitio 1 referenciando la categoría del sitio 2
    pub_invalida = Publicacion(
        sitio_id=sitio_1.sitio_id,  # Sitio 1
        categoria_id=cat_sitio_2.categoria_id,  # Categoría del Sitio 2
        plantilla_id=plantilla.plantilla_id,
        autor_id=admin.usuario_id,
        titulo="Prueba Inyección Categoría Cruzada",
        slug="prueba-cruzada",
        contenido="<p>Texto</p>",
        estado=EstadoPublicacion.BORRADOR
    )
    db_session.add(pub_invalida)

    # La base de datos DEBE rechazar la inserción por violación de clave foránea compuesta
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_restriccion_check_coherencia_estados_publicacion(db_session):
    """
    Restricción (b): CHECK de coherencia de estados y marcas de tiempo:
    - BORRADOR: published_at y archived_at nulos.
    - PUBLICADA: published_at con valor, archived_at nulo.
    - ARCHIVADA: ambos con valor.
    """
    sitio = db_session.query(Sitio).filter(Sitio.slug == "blogdev").first()
    admin = db_session.query(Usuario).filter(Usuario.rol == RolUsuario.ADMINISTRADOR).first()
    plantilla = db_session.query(Plantilla).filter(Plantilla.nombre == "Estándar").first()
    ahora = datetime.now(timezone.utc)

    # Caso 1 Violación: BORRADOR con published_at no nulo
    pub_borrador_invalido = Publicacion(
        sitio_id=sitio.sitio_id,
        plantilla_id=plantilla.plantilla_id,
        autor_id=admin.usuario_id,
        titulo="Borrador Inválido",
        slug="borrador-invalido",
        contenido="<p>Contenido</p>",
        estado=EstadoPublicacion.BORRADOR,
        published_at=ahora  # Incoherente para borrador
    )
    db_session.add(pub_borrador_invalido)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Caso 2 Violación: PUBLICADA sin published_at
    pub_publicada_invalida = Publicacion(
        sitio_id=sitio.sitio_id,
        plantilla_id=plantilla.plantilla_id,
        autor_id=admin.usuario_id,
        titulo="Publicada Inválida",
        slug="publicada-invalida",
        contenido="<p>Contenido</p>",
        estado=EstadoPublicacion.PUBLICADA,
        published_at=None  # Incoherente para publicada
    )
    db_session.add(pub_publicada_invalida)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Caso 3 Violación: ARCHIVADA sin archived_at
    pub_archivada_invalida = Publicacion(
        sitio_id=sitio.sitio_id,
        plantilla_id=plantilla.plantilla_id,
        autor_id=admin.usuario_id,
        titulo="Archivada Inválida",
        slug="archivada-invalida",
        contenido="<p>Contenido</p>",
        estado=EstadoPublicacion.ARCHIVADA,
        published_at=ahora,
        archived_at=None  # Incoherente para archivada
    )
    db_session.add(pub_archivada_invalida)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Caso 4 Válido: BORRADOR con fechas nulas
    pub_valida = Publicacion(
        sitio_id=sitio.sitio_id,
        plantilla_id=plantilla.plantilla_id,
        autor_id=admin.usuario_id,
        titulo="Borrador Válido",
        slug="borrador-valido",
        contenido="<p>Contenido</p>",
        estado=EstadoPublicacion.BORRADOR,
        published_at=None,
        archived_at=None
    )
    db_session.add(pub_valida)
    db_session.commit()
    assert pub_valida.publicacion_id is not None


def test_endpoint_health(client):
    """Verifica el endpoint GET /health del sistema."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ONLINE"
    assert data["database"] == "HEALTHY"
    assert "version" in data
