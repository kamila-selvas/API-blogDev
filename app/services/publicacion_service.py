"""
Servicio para la lógica de negocio de Publicaciones.
Implementa:
- Regla R2: Visibilidad y aislamiento de borradores para rol USUARIO vs ADMINISTRADOR.
- Regla R3: Ciclo de vida (BORRADOR -> PUBLICADA -> ARCHIVADA terminal),
            inmutabilidad de sitio_id y autor_id, generación de despliegue en edición de publicadas,
            prohibición de borrado físico de publicaciones no borradores.
- Regla R1: Validación de pertenencia de categoría al sitio (422 CATEGORIA_DE_OTRO_SITIO).
- Regla 9: Validación estricta de invariantes al publicar (422 PUBLICACION_INCOMPLETA).
"""
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.models.usuario import Usuario, RolUsuario
from app.models.publicacion import Publicacion, EstadoPublicacion
from app.models.despliegue import Despliegue, MotivoDespliegue, EstadoDespliegue
from app.models.base import obtener_ahora_utc
from app.schemas.publicacion import (
    PublicacionCreate,
    PublicacionUpdate,
    PublicacionPreviewResponse,
    PublicacionRead
)
from app.schemas.sitio import SitioRead
from app.schemas.categoria import CategoriaRead
from app.schemas.plantilla import PlantillaRead
from app.core.sanitizer import sanear_html
from app.repositories.publicacion_repository import PublicacionRepository
from app.repositories.sitio_repository import SitioRepository
from app.repositories.categoria_repository import CategoriaRepository
from app.repositories.plantilla_repository import PlantillaRepository
from app.integrations.api2_client import API2Client


class PublicacionService:
    def __init__(self, db: Session, api2_client: Optional[API2Client] = None):
        self.db = db
        self.repo = PublicacionRepository(db)
        self.sitio_repo = SitioRepository(db)
        self.categoria_repo = CategoriaRepository(db)
        self.plantilla_repo = PlantillaRepository(db)
        self.api2_client = api2_client or API2Client()

    def crear_publicacion(self, autor: Usuario, datos: PublicacionCreate) -> Publicacion:
        # 1. Verificar que el sitio existe
        sitio = self.sitio_repo.obtener_por_id(datos.sitio_id)
        if not sitio:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"codigo": "SITIO_NO_ENCONTRADO", "mensaje": f"No se encontró el sitio con ID {datos.sitio_id}."}
            )

        # 2. Slug único por sitio
        slug_limpio = datos.slug.strip().lower()
        if self.repo.obtener_por_sitio_y_slug(datos.sitio_id, slug_limpio):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"codigo": "SLUG_DUPLICADO", "mensaje": f"Ya existe una publicación con el slug '{slug_limpio}' en este sitio."}
            )

        # 3. Validar o asignar plantilla
        plantilla_id = datos.plantilla_id
        if plantilla_id is None:
            plantilla_default = self.plantilla_repo.obtener_por_nombre("Estándar")
            if not plantilla_default:
                plantillas = self.plantilla_repo.listar()
                plantilla_id = plantillas[0].plantilla_id if plantillas else 1
            else:
                plantilla_id = plantilla_default.plantilla_id
        else:
            if not self.plantilla_repo.obtener_por_id(plantilla_id):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail={"codigo": "PLANTILLA_NO_ENCONTRADA", "mensaje": "La plantilla seleccionada no existe."}
                )

        # 4. Validar categoría si se proporciona (R1)
        if datos.categoria_id is not None:
            cat = self.categoria_repo.obtener_por_id(datos.categoria_id)
            if not cat or cat.sitio_id != datos.sitio_id:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail={"codigo": "CATEGORIA_DE_OTRO_SITIO", "mensaje": "La categoría no pertenece al sitio de la publicación."}
                )

        # 5. Saneamiento de HTML
        contenido_saneado = sanear_html(datos.contenido)

        # Crear siempre en estado BORRADOR
        nueva_pub = Publicacion(
            sitio_id=datos.sitio_id,
            categoria_id=datos.categoria_id,
            plantilla_id=plantilla_id,
            autor_id=autor.usuario_id,
            titulo=datos.titulo.strip(),
            slug=slug_limpio,
            contenido=contenido_saneado,
            resumen=datos.resumen.strip() if datos.resumen else None,
            imagen_url=datos.imagen_url.strip() if datos.imagen_url else None,
            estado=EstadoPublicacion.BORRADOR
        )
        return self.repo.crear(nueva_pub)

    def listar_publicaciones(
        self,
        usuario_actual: Usuario,
        sitio_id: Optional[int] = None,
        estado: Optional[EstadoPublicacion] = None,
        categoria_id: Optional[int] = None,
        skip: int = 0,
        limit: int = 50
    ) -> List[Publicacion]:
        # Regla R2: Aislamiento por rol
        if usuario_actual.rol == RolUsuario.USUARIO:
            if estado in (EstadoPublicacion.PUBLICADA, EstadoPublicacion.ARCHIVADA):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail={"codigo": "SIN_PERMISO", "mensaje": "Un usuario estándar solo puede consultar sus propios borradores."}
                )
            # Solo puede ver sus propios borradores
            return self.repo.listar(
                sitio_id=sitio_id,
                estado=EstadoPublicacion.BORRADOR,
                categoria_id=categoria_id,
                autor_id=usuario_actual.usuario_id,
                skip=skip,
                limit=limit
            )

        # ADMINISTRADOR puede ver cualquier estado y autor
        return self.repo.listar(
            sitio_id=sitio_id,
            estado=estado,
            categoria_id=categoria_id,
            autor_id=None,
            skip=skip,
            limit=limit
        )

    def obtener_publicacion(self, usuario_actual: Usuario, publicacion_id: int) -> Publicacion:
        pub = self.repo.obtener_por_id(publicacion_id)
        if not pub:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"codigo": "NO_ENCONTRADO", "mensaje": f"No se encontró la publicación con ID {publicacion_id}."}
            )

        # Regla R2: Privacidad estricta para USUARIO (404 si es ajeno o no es borrador)
        if usuario_actual.rol == RolUsuario.USUARIO:
            if pub.autor_id != usuario_actual.usuario_id or pub.estado != EstadoPublicacion.BORRADOR:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail={"codigo": "NO_ENCONTRADO", "mensaje": f"No se encontró la publicación con ID {publicacion_id}."}
                )

        return pub

    def actualizar_publicacion(
        self,
        usuario_actual: Usuario,
        publicacion_id: int,
        datos: PublicacionUpdate
    ) -> Publicacion:
        pub = self.obtener_publicacion(usuario_actual, publicacion_id)

        # Regla R3: ARCHIVADA es terminal
        if pub.estado == EstadoPublicacion.ARCHIVADA:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"codigo": "PUBLICACION_ARCHIVADA", "mensaje": "La publicación está archivada y no puede ser modificada."}
            )

        # Regla R2: Un USUARIO solo puede editar sus propios borradores (ya filtrado por obtener_publicacion)
        hubo_cambios_reales = False

        # Validar cambio de slug
        if datos.slug is not None:
            slug_limpio = datos.slug.strip().lower()
            if slug_limpio != pub.slug:
                existente = self.repo.obtener_por_sitio_y_slug(pub.sitio_id, slug_limpio)
                if existente and existente.publicacion_id != publicacion_id:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail={"codigo": "SLUG_DUPLICADO", "mensaje": f"Ya existe otra publicación con el slug '{slug_limpio}' en este sitio."}
                    )
                pub.slug = slug_limpio
                hubo_cambios_reales = True

        # Validar cambio de categoría (R1)
        if datos.categoria_id is not None and datos.categoria_id != pub.categoria_id:
            cat = self.categoria_repo.obtener_por_id(datos.categoria_id)
            if not cat or cat.sitio_id != pub.sitio_id:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail={"codigo": "CATEGORIA_DE_OTRO_SITIO", "mensaje": "La categoría no pertenece al sitio de la publicación."}
                )
            pub.categoria_id = datos.categoria_id
            hubo_cambios_reales = True

        # Validar plantilla
        if datos.plantilla_id is not None and datos.plantilla_id != pub.plantilla_id:
            if not self.plantilla_repo.obtener_por_id(datos.plantilla_id):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail={"codigo": "PLANTILLA_NO_ENCONTRADA", "mensaje": "La plantilla seleccionada no existe."}
                )
            pub.plantilla_id = datos.plantilla_id
            hubo_cambios_reales = True

        if datos.titulo is not None:
            titulo_limpio = datos.titulo.strip()
            if titulo_limpio != pub.titulo:
                pub.titulo = titulo_limpio
                hubo_cambios_reales = True

        if datos.contenido is not None:
            contenido_saneado = sanear_html(datos.contenido)
            if contenido_saneado != pub.contenido:
                pub.contenido = contenido_saneado
                hubo_cambios_reales = True

        if datos.resumen is not None:
            resumen_limpio = datos.resumen.strip() if datos.resumen else None
            if resumen_limpio != pub.resumen:
                pub.resumen = resumen_limpio
                hubo_cambios_reales = True

        if datos.imagen_url is not None:
            imagen_limpia = datos.imagen_url.strip() if datos.imagen_url else None
            if imagen_limpia != pub.imagen_url:
                pub.imagen_url = imagen_limpia
                hubo_cambios_reales = True

        pub.updated_at = obtener_ahora_utc()

        # Regla R3: Editar una PUBLICADA con cambios reales genera Despliegue en la misma transacción y notifica a API 2
        despliegue_id = None
        if pub.estado == EstadoPublicacion.PUBLICADA and hubo_cambios_reales:
            despliegue = Despliegue(
                sitio_id=pub.sitio_id,
                publicacion_id=pub.publicacion_id,
                motivo=MotivoDespliegue.EDICION,
                solicitado_por=usuario_actual.usuario_id,
                estado=EstadoDespliegue.SOLICITADO
            )
            self.db.add(despliegue)
            self.db.commit()
            self.db.refresh(pub)
            despliegue_id = despliegue.despliegue_id

            # Notificar a API 2 después del commit
            exito, error_msg = self.api2_client.solicitar_generacion(
                despliegue_id=despliegue.despliegue_id,
                sitio_id=pub.sitio_id,
                motivo=MotivoDespliegue.EDICION.value
            )
            if not exito:
                despliegue.estado = EstadoDespliegue.FALLIDO
                despliegue.detalle_error = error_msg
                despliegue.finished_at = obtener_ahora_utc()
                self.db.commit()
        else:
            self.repo.actualizar(pub)

        # Asignar atributo dinámico para schema
        setattr(pub, "despliegue_id", despliegue_id)
        return pub

    def publicar_publicacion(self, admin: Usuario, publicacion_id: int) -> Publicacion:
        pub = self.repo.obtener_por_id(publicacion_id)
        if not pub:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"codigo": "NO_ENCONTRADO", "mensaje": f"No se encontró la publicación con ID {publicacion_id}."}
            )

        # Regla 10: Transición inválida -> 409
        if pub.estado == EstadoPublicacion.PUBLICADA:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"codigo": "CONFLICTO", "mensaje": "La publicación ya se encuentra en estado PUBLICADA."}
            )

        if pub.estado == EstadoPublicacion.ARCHIVADA:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"codigo": "PUBLICACION_ARCHIVADA", "mensaje": "La publicación archivada no puede volver a publicarse."}
            )

        # Regla 9: Verificación de invariantes al publicar
        faltantes = []
        if not pub.titulo or not pub.titulo.strip():
            faltantes.append("titulo")
        if not pub.slug or not pub.slug.strip():
            faltantes.append("slug")
        if not pub.contenido or not pub.contenido.strip():
            faltantes.append("contenido")
        if pub.categoria_id is None:
            faltantes.append("categoria_id")
        if pub.plantilla_id is None:
            faltantes.append("plantilla_id")

        if faltantes:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "codigo": "PUBLICACION_INCOMPLETA",
                    "mensaje": "No se puede publicar: faltan campos obligatorios.",
                    "detalles": faltantes
                }
            )

        # Validar coherencia de categoría con sitio (R1)
        cat = self.categoria_repo.obtener_por_id(pub.categoria_id)
        if not cat or cat.sitio_id != pub.sitio_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"codigo": "CATEGORIA_DE_OTRO_SITIO", "mensaje": "La categoría no pertenece al sitio de la publicación."}
            )

        # Transición a PUBLICADA
        ahora = obtener_ahora_utc()
        pub.estado = EstadoPublicacion.PUBLICADA
        pub.published_at = ahora
        pub.archived_at = None
        pub.updated_at = ahora

        # Crear Despliegue con motivo PUBLICACION en la misma transacción
        despliegue = Despliegue(
            sitio_id=pub.sitio_id,
            publicacion_id=pub.publicacion_id,
            motivo=MotivoDespliegue.PUBLICACION,
            solicitado_por=admin.usuario_id,
            estado=EstadoDespliegue.SOLICITADO
        )
        self.db.add(despliegue)
        self.db.commit()
        self.db.refresh(pub)

        despliegue_id = despliegue.despliegue_id

        # Notificar a API 2 después del commit
        exito, error_msg = self.api2_client.solicitar_generacion(
            despliegue_id=despliegue.despliegue_id,
            sitio_id=pub.sitio_id,
            motivo=MotivoDespliegue.PUBLICACION.value
        )
        if not exito:
            despliegue.estado = EstadoDespliegue.FALLIDO
            despliegue.detalle_error = error_msg
            despliegue.finished_at = obtener_ahora_utc()
            self.db.commit()

        setattr(pub, "despliegue_id", despliegue_id)
        return pub

    def archivar_publicacion(self, admin: Usuario, publicacion_id: int) -> Publicacion:
        pub = self.repo.obtener_por_id(publicacion_id)
        if not pub:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"codigo": "NO_ENCONTRADO", "mensaje": f"No se encontró la publicación con ID {publicacion_id}."}
            )

        # Regla R3: ARCHIVADA es terminal
        if pub.estado == EstadoPublicacion.ARCHIVADA:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"codigo": "PUBLICACION_ARCHIVADA", "mensaje": "La publicación ya se encuentra archivada."}
            )

        if pub.estado == EstadoPublicacion.BORRADOR:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"codigo": "TRANSICION_INVALIDA", "mensaje": "Solo se pueden archivar publicaciones que hayan sido publicadas previamente."}
            )

        # Transición de PUBLICADA a ARCHIVADA
        ahora = obtener_ahora_utc()
        pub.estado = EstadoPublicacion.ARCHIVADA
        pub.archived_at = ahora
        pub.updated_at = ahora

        # Despliegue con motivo ARCHIVADO
        despliegue = Despliegue(
            sitio_id=pub.sitio_id,
            publicacion_id=pub.publicacion_id,
            motivo=MotivoDespliegue.ARCHIVADO,
            solicitado_por=admin.usuario_id,
            estado=EstadoDespliegue.SOLICITADO
        )
        self.db.add(despliegue)
        self.db.commit()
        self.db.refresh(pub)

        despliegue_id = despliegue.despliegue_id

        # Notificar a API 2 después del commit
        exito, error_msg = self.api2_client.solicitar_generacion(
            despliegue_id=despliegue.despliegue_id,
            sitio_id=pub.sitio_id,
            motivo=MotivoDespliegue.ARCHIVADO.value
        )
        if not exito:
            despliegue.estado = EstadoDespliegue.FALLIDO
            despliegue.detalle_error = error_msg
            despliegue.finished_at = obtener_ahora_utc()
            self.db.commit()

        setattr(pub, "despliegue_id", despliegue_id)
        return pub

    def eliminar_publicacion(self, admin: Usuario, publicacion_id: int) -> None:
        pub = self.repo.obtener_por_id(publicacion_id)
        if not pub:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"codigo": "NO_ENCONTRADO", "mensaje": f"No se encontró la publicación con ID {publicacion_id}."}
            )

        # Regla R3: Solo se pueden eliminar borradores que NUNCA hayan sido publicados
        if pub.estado != EstadoPublicacion.BORRADOR or pub.published_at is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "codigo": "PUBLICACION_NO_ELIMINABLE",
                    "mensaje": "Solo se pueden eliminar borradores que nunca hayan sido publicados."
                }
            )

        self.repo.eliminar(pub)

    def previsualizar_publicacion(self, usuario_actual: Usuario, publicacion_id: int) -> PublicacionPreviewResponse:
        pub = self.obtener_publicacion(usuario_actual, publicacion_id)

        sitio = self.sitio_repo.obtener_por_id(pub.sitio_id)
        plantilla = self.plantilla_repo.obtener_por_id(pub.plantilla_id)
        categoria = self.categoria_repo.obtener_por_id(pub.categoria_id) if pub.categoria_id else None

        html_preview = f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <title>Previsualización: {pub.titulo}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; padding: 2rem; max-width: 800px; margin: auto; }}
    .badge {{ display: inline-block; padding: 0.25rem 0.5rem; background: #e2e8f0; border-radius: 4px; font-size: 0.875rem; }}
    .preview-header {{ margin-bottom: 2rem; border-bottom: 1px solid #e2e8f0; padding-bottom: 1rem; }}
  </style>
</head>
<body>
  <div class="preview-header">
    <span class="badge">Sitio: {sitio.nombre}</span>
    <span class="badge">Plantilla: {plantilla.nombre}</span>
    {f'<span class="badge">Categoría: {categoria.nombre}</span>' if categoria else ''}
    <h1>{pub.titulo}</h1>
    {f'<p><em>{pub.resumen}</em></p>' if pub.resumen else ''}
  </div>
  <main class="preview-body">
    {pub.contenido}
  </main>
</body>
</html>"""

        return PublicacionPreviewResponse(
            publicacion=PublicacionRead.model_validate(pub),
            sitio=SitioRead.model_validate(sitio),
            plantilla=PlantillaRead.model_validate(plantilla),
            categoria=CategoriaRead.model_validate(categoria) if categoria else None,
            html_preview=html_preview
        )
