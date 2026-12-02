"""
Esquemas Pydantic para la respuesta de métricas (API 3: GraphQL GA4 y Search Console).
Regla 8: Las métricas corresponden al sitio y no se inventan:
si no hay datos reales, devuelve valores nulos con un mensaje claro.
"""
from typing import Optional, Dict, Any
from pydantic import BaseModel


class RendimientoSearchConsole(BaseModel):
    impresiones: Optional[int] = None
    clics: Optional[int] = None
    ctr: Optional[float] = None
    posicion_media: Optional[float] = None


class DatosMetricas(BaseModel):
    visitas_totales: Optional[int] = None
    usuarios_unicos: Optional[int] = None
    paginas_vistas: Optional[int] = None
    tiempo_promedio_segundos: Optional[float] = None
    tasa_rebote: Optional[float] = None
    fuente_trafico_principal: Optional[str] = None
    search_console: Optional[RendimientoSearchConsole] = None


class MetricasResponse(BaseModel):
    sitio_id: int
    disponible: bool
    mensaje: str
    datos: Optional[DatosMetricas] = None
