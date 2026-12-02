"""
Cliente HTTP para comunicación con API 3 (Métricas analíticas vía GraphQL: GA4 y Search Console).
Regla 8: Las métricas corresponden al sitio seleccionado y no se inventan:
si no hay datos reales, devuelve valores nulos con un mensaje claro, nunca números falsos.
"""
import logging
from typing import Tuple, Optional, Dict, Any
import httpx
from app.core.config import settings

logger = logging.getLogger("cms_core.integrations.api3")

QUERY_METRICAS = """
query ObtenerMetricas($sitioId: Int!, $fechaInicio: String, $fechaFin: String) {
  metricas(sitioId: $sitioId, fechaInicio: $fechaInicio, fechaFin: $fechaFin) {
    visitasTotales
    usuariosUnicos
    paginasVistas
    tiempoPromedioSegundos
    tasaRebote
    fuenteTraficoPrincipal
    rendimientoSearchConsole {
      impresiones
      clics
      ctr
      posicionMedia
    }
  }
}
"""


class API3Client:
    def __init__(self, endpoint_url: Optional[str] = None, service_key: Optional[str] = None):
        self.endpoint_url = endpoint_url or settings.API3_URL
        self.service_key = service_key or settings.SERVICE_KEY
        self.timeout = settings.EXTERNAL_API_TIMEOUT_SECONDS

    def consultar_metricas(
        self,
        sitio_id: int,
        fecha_inicio: Optional[str] = None,
        fecha_fin: Optional[str] = None
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Consulta métricas a API 3 mediante GraphQL.
        Retorna (disponible, mensaje, datos).
        """
        headers = {
            "X-Service-Key": self.service_key,
            "Content-Type": "application/json"
        }
        payload = {
            "query": QUERY_METRICAS,
            "variables": {
                "sitioId": sitio_id,
                "fechaInicio": fecha_inicio,
                "fechaFin": fecha_fin
            }
        }

        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(self.endpoint_url, json=payload, headers=headers)
                if res.status_code != 200:
                    return False, f"Servicio de analítica respondió con código {res.status_code}.", None

                body = res.json()
                if "errors" in body and body["errors"]:
                    return False, "Error en la consulta de analítica.", None

                data = body.get("data", {}).get("metricas")
                if not data:
                    return True, "No se registran métricas para este sitio en el rango de fechas seleccionado.", None

                # Mapear estructura GraphQL a snake_case
                sc = data.get("rendimientoSearchConsole")
                search_console_datos = None
                if sc:
                    search_console_datos = {
                        "impresiones": sc.get("impresiones"),
                        "clics": sc.get("clics"),
                        "ctr": sc.get("ctr"),
                        "posicion_media": sc.get("posicionMedia")
                    }

                datos_formateados = {
                    "visitas_totales": data.get("visitasTotales"),
                    "usuarios_unicos": data.get("usuariosUnicos"),
                    "paginas_vistas": data.get("paginasVistas"),
                    "tiempo_promedio_segundos": data.get("tiempoPromedioSegundos"),
                    "tasa_rebote": data.get("tasaRebote"),
                    "fuente_trafico_principal": data.get("fuenteTraficoPrincipal"),
                    "search_console": search_console_datos
                }
                return True, "Métricas obtenidas correctamente.", datos_formateados

        except httpx.TimeoutException:
            logger.warning(f"Timeout al conectar con API 3 ({self.endpoint_url})")
            return False, "Servicio de analítica (API 3) no disponible temporalmente por tiempo de espera.", None

        except httpx.RequestError as exc:
            logger.warning(f"Error de conexión con API 3 ({self.endpoint_url}): {exc}")
            return False, "Servicio de analítica (API 3) no disponible temporalmente.", None
