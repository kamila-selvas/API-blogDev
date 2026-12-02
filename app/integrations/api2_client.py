"""
Cliente HTTP para comunicación con API 2 (Generador y Despliegue Astro/Vercel).
Utiliza httpx con timeout de 5 segundos y autenticación mediante X-Service-Key.
Regla 11: Si la API 2 falla, la publicación NO se revierte: el despliegue queda FALLIDO con su detalle.
"""
import logging
from typing import Tuple, Optional
import httpx
from app.core.config import settings

logger = logging.getLogger("cms_core.integrations.api2")


class API2Client:
    def __init__(self, base_url: Optional[str] = None, service_key: Optional[str] = None):
        self.base_url = (base_url or settings.API2_URL).rstrip("/")
        self.service_key = service_key or settings.SERVICE_KEY
        self.timeout = settings.EXTERNAL_API_TIMEOUT_SECONDS

    def solicitar_generacion(
        self,
        despliegue_id: int,
        sitio_id: int,
        motivo: str
    ) -> Tuple[bool, Optional[str]]:
        """
        Envía solicitud de generación a API 2.
        Retorna (exito, detalle_error).
        """
        url = f"{self.base_url}/generaciones"
        headers = {
            "X-Service-Key": self.service_key,
            "Content-Type": "application/json"
        }
        payload = {
            "despliegue_id": despliegue_id,
            "sitio_id": sitio_id,
            "motivo": motivo
        }

        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(url, json=payload, headers=headers)
                if res.status_code in (200, 201, 202):
                    return True, None
                error_msg = f"API 2 respondió con código {res.status_code}: {res.text[:200]}"
                logger.warning(error_msg)
                return False, error_msg

        except httpx.TimeoutException:
            error_msg = f"Timeout ({self.timeout}s) agotado al contactar API 2 ({url})."
            logger.error(error_msg)
            return False, error_msg

        except httpx.RequestError as exc:
            error_msg = f"Error de conexión con API 2 ({url}): {str(exc)}"
            logger.error(error_msg)
            return False, error_msg
