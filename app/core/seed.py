"""
Módulo de sembrado (Seed) de datos iniciales requeridos:
- Plantilla «Estándar»
- Usuarios base (ADMINISTRADOR y USUARIO)
- Sitios web iniciales (Blog personal y Landing profesional)
"""
import logging
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.security import hashear_password
from app.models.plantilla import Plantilla
from app.models.usuario import Usuario, RolUsuario
from app.models.sitio import Sitio

logger = logging.getLogger("cms_core.seed")


def sembrar_datos_iniciales(db: Session) -> None:
    """Inserta datos requeridos si aún no existen en la base de datos."""
    # 1. Sembrar Plantilla «Estándar»
    plantilla_estandar = db.query(Plantilla).filter(Plantilla.nombre == "Estándar").first()
    if not plantilla_estandar:
        logger.info("Sembrando plantilla Estándar...")
        plantilla_estandar = Plantilla(
            nombre="Estándar",
            descripcion="Plantilla estándar institucional para renderizado de artículos y páginas."
        )
        db.add(plantilla_estandar)

    # 2. Sembrar Usuario Administrador
    admin = db.query(Usuario).filter(Usuario.email == settings.ADMIN_EMAIL).first()
    if not admin:
        logger.info(f"Sembrando usuario administrador ({settings.ADMIN_EMAIL})...")
        admin = Usuario(
            email=settings.ADMIN_EMAIL,
            nombre=settings.ADMIN_NOMBRE,
            password_hash=hashear_password(settings.ADMIN_PASSWORD),
            rol=RolUsuario.ADMINISTRADOR,
            activo=True
        )
        db.add(admin)

    # 3. Sembrar Usuario Redactor estándar
    user = db.query(Usuario).filter(Usuario.email == settings.USER_EMAIL).first()
    if not user:
        logger.info(f"Sembrando usuario redactor ({settings.USER_EMAIL})...")
        user = Usuario(
            email=settings.USER_EMAIL,
            nombre=settings.USER_NOMBRE,
            password_hash=hashear_password(settings.USER_PASSWORD),
            rol=RolUsuario.USUARIO,
            activo=True
        )
        db.add(user)

    # 4. Sembrar Sitios Iniciales
    sitio_blog = db.query(Sitio).filter(Sitio.slug == "blogdev").first()
    if not sitio_blog:
        logger.info("Sembrando sitio BlogDev...")
        sitio_blog = Sitio(
            nombre="BlogDev Personal",
            slug="blogdev",
            url_destino="https://blogdev.local",
            configuracion={"tema": "desarrollo", "descripcion": "Blog personal de ingeniería de software"}
        )
        db.add(sitio_blog)

    sitio_landing = db.query(Sitio).filter(Sitio.slug == "landing").first()
    if not sitio_landing:
        logger.info("Sembrando sitio Landing profesional...")
        sitio_landing = Sitio(
            nombre="Landing Profesional",
            slug="landing",
            url_destino="https://landing.local",
            configuracion={"tema": "profesional", "descripcion": "Portafolio y servicios profesionales"}
        )
        db.add(sitio_landing)

    db.commit()
    logger.info("Datos iniciales sembrados con éxito.")
