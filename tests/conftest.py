"""
Configuración compartida de pytest para la suite de pruebas de cms-core-api.
Configura un motor SQLite en memoria aislado con StaticPool y foreign keys activas.
"""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from app.core.database import Base, get_db
from app.core.security import hashear_password, crear_token_acceso
from app.core.seed import sembrar_datos_iniciales
from app.models.usuario import Usuario, RolUsuario
from app.models.sitio import Sitio
from app.models.plantilla import Plantilla
from app.main import app

# Motor SQLite en memoria con StaticPool para compartir el estado entre hilos
test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, expire_on_commit=False)


@pytest.fixture(scope="function")
def db_session():
    """Genera una base de datos limpia en memoria y ejecuta el sembrado base."""
    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()
    try:
        sembrar_datos_iniciales(session)
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="function")
def client(db_session):
    """Cliente HTTP de pruebas para FastAPI con la sesión de BD inyectada."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app, raise_server_exceptions=True) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture(scope="function")
def token_admin(db_session):
    """Genera un token JWT de autenticación para el usuario ADMINISTRADOR."""
    admin = db_session.query(Usuario).filter(Usuario.rol == RolUsuario.ADMINISTRADOR).first()
    info = crear_token_acceso(usuario_id=admin.usuario_id, claims_adicionales={"rol": admin.rol.value})
    return info["token"]


@pytest.fixture(scope="function")
def headers_admin(token_admin):
    """Headers HTTP con Authorization Bearer para ADMINISTRADOR."""
    return {"Authorization": f"Bearer {token_admin}"}


@pytest.fixture(scope="function")
def token_usuario(db_session):
    """Genera un token JWT de autenticación para un usuario estándar (USUARIO)."""
    user = db_session.query(Usuario).filter(Usuario.rol == RolUsuario.USUARIO).first()
    info = crear_token_acceso(usuario_id=user.usuario_id, claims_adicionales={"rol": user.rol.value})
    return info["token"]


@pytest.fixture(scope="function")
def headers_usuario(token_usuario):
    """Headers HTTP con Authorization Bearer para USUARIO."""
    return {"Authorization": f"Bearer {token_usuario}"}


@pytest.fixture(autouse=True)
def mock_api2_generacion(monkeypatch):
    """Por defecto en tests, simula respuesta exitosa de API 2 para velocidad y aislamiento."""
    from app.integrations.api2_client import API2Client
    monkeypatch.setattr(API2Client, "solicitar_generacion", lambda self, despliegue_id, sitio_id, motivo: (True, None))
