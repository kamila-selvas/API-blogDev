"""
Punto de entrada principal de la aplicación FastAPI (API 1: cms-core-api).
Configura middlewares, manejadores de errores en formato unificado,
rutas de la API y ciclo de vida (sembrado inicial y tarea de purga en segundo plano).
"""
import asyncio
from contextlib import asynccontextmanager
import logging
import os
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.database import engine, Base, SessionLocal
from app.core.seed import sembrar_datos_iniciales
from app.services.auth_service import AuthService
import app.models  # Asegura registro de modelos SQLAlchemy

# Routers
from app.controllers.health_controller import router as health_router
from app.controllers.auth_controller import router as auth_router
from app.controllers.usuarios_controller import router as usuarios_router
from app.controllers.sitios_controller import router as sitios_router
from app.controllers.categorias_controller import router as categorias_router
from app.controllers.plantillas_controller import router as plantillas_router
from app.controllers.publicaciones_controller import router as publicaciones_router
from app.controllers.despliegues_controller import router as despliegues_router
from app.controllers.exportacion_controller import router as exportacion_router
from app.controllers.metricas_controller import router as metricas_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("cms_core")


async def _tarea_periodica_purga_tokens():
    """
    Regla R4: Tarea en segundo plano que purga tokens vencidos cada hora,
    sin dependencias externas adicionales.
    """
    while True:
        try:
            await asyncio.sleep(3600)  # Cada hora
            db = SessionLocal()
            try:
                AuthService.purgar_tokens_vencidos(db)
            finally:
                db.close()
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error(f"Error en tarea periódica de purga de tokens: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Ciclo de vida de la aplicación: inicialización de BD y tareas en segundo plano."""
    if os.environ.get("VERCEL"):
        yield
        return

    logger.info("Iniciando cms-core-api: Verificando tablas de base de datos...")
    Base.metadata.create_all(bind=engine)

    # Sembrado inicial y purga al arrancar (R4)
    db = SessionLocal()
    try:
        sembrar_datos_iniciales(db)
        AuthService.purgar_tokens_vencidos(db)
    except Exception as e:
        logger.error(f"Error al sembrar datos iniciales o purgar: {e}")
        db.rollback()
    finally:
        db.close()

    # Iniciar tarea en segundo plano de purga horaria
    task_purga = asyncio.create_task(_tarea_periodica_purga_tokens())

    yield

    # Cancelar tarea en segundo plano limpiamente
    task_purga.cancel()
    try:
        await task_purga
    except asyncio.CancelledError:
        pass
    logger.info("Deteniendo cms-core-api.")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="""
API 1 («API de Gestión de Contenidos», cms-core-api).
Núcleo del CMS para administración editorial de sitios web estáticos.
Decisiones de diseño del proyecto:
- R1: Categorías por sitio y no intercambiables.
- R2: Control de roles validado en backend con dependencias FastAPI.
- R3: Ciclo de vida estricto (ARCHIVADA es terminal, no hay borrado físico de publicadas).
- R4: Cierre de sesión con lista de revocación en base de datos y purga periódica.
""",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)

# Configuración de CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Formato de error estricto: {"error": {"codigo": "...", "mensaje": "...", "detalles": [...]}}
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Manejador unificado para errores de validación de esquemas (HTTP 422)."""
    detalles = []
    for err in exc.errors():
        campo = " -> ".join(str(loc) for loc in err.get("loc", []))
        detalles.append(f"{campo}: {err.get('msg')}")

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": {
                "codigo": "VALIDACION_FALLIDA",
                "mensaje": "Los datos enviados no cumplen con el formato o reglas esperadas.",
                "detalles": detalles
            }
        }
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Manejador unificado para excepciones HTTP estándar."""
    codigo = "ERROR_PETICION"
    if exc.status_code == 401:
        codigo = "NO_AUTENTICADO"
    elif exc.status_code == 403:
        codigo = "SIN_PERMISO"
    elif exc.status_code == 404:
        codigo = "NO_ENCONTRADO"
    elif exc.status_code == 409:
        codigo = "CONFLICTO"

    mensaje = exc.detail if isinstance(exc.detail, str) else "Error procesando la solicitud."
    detalles = []
    if isinstance(exc.detail, dict):
        codigo = exc.detail.get("codigo", codigo)
        mensaje = exc.detail.get("mensaje", mensaje)
        detalles = exc.detail.get("detalles", [])

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "codigo": codigo,
                "mensaje": mensaje,
                "detalles": detalles
            }
        }
    )


# Registrar routers de la API
app.include_router(health_router)
app.include_router(auth_router, prefix=settings.API_V1_PREFIX)
app.include_router(usuarios_router, prefix=settings.API_V1_PREFIX)
app.include_router(sitios_router, prefix=settings.API_V1_PREFIX)
app.include_router(categorias_router, prefix=settings.API_V1_PREFIX)
app.include_router(plantillas_router, prefix=settings.API_V1_PREFIX)
app.include_router(publicaciones_router, prefix=settings.API_V1_PREFIX)
app.include_router(despliegues_router, prefix=settings.API_V1_PREFIX)
app.include_router(exportacion_router, prefix=settings.API_V1_PREFIX)
app.include_router(metricas_router, prefix=settings.API_V1_PREFIX)
