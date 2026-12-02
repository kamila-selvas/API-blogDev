"""
Utilidad de saneamiento de HTML seguro para el contenido de publicaciones
generado desde el editor de texto enriquecido / Markdown.
Utiliza nh3 (basado en Ammonia de Rust) para máxima seguridad y rendimiento.
"""
from typing import Optional
import nh3

# Conjunto de etiquetas HTML seguras permitidas en el contenido editorial
TAGS_PERMITIDOS = {
    "h1", "h2", "h3", "h4", "h5", "h6",
    "p", "br", "hr",
    "strong", "b", "em", "i", "u", "s", "strike", "mark",
    "ul", "ol", "li",
    "blockquote", "pre", "code",
    "a", "img",
    "table", "thead", "tbody", "tfoot", "tr", "th", "td",
    "figure", "figcaption", "span"
}

# Atributos permitidos por etiqueta
ATRIBUTOS_PERMITIDOS = {
    "*": {"class", "id", "title"},
    "a": {"href", "target", "rel"},
    "img": {"src", "alt", "width", "height", "loading"},
    "th": {"colspan", "rowspan", "scope"},
    "td": {"colspan", "rowspan"}
}


def sanear_html(html_crudo: Optional[str]) -> str:
    """
    Limpia y sanitiza el código HTML recibido, eliminando scripts,
    eventos inline (onclick, etc.) y etiquetas inseguras.
    """
    if not html_crudo:
        return ""

    return nh3.clean(
        html_crudo,
        tags=TAGS_PERMITIDOS,
        attributes=ATRIBUTOS_PERMITIDOS,
        link_rel=None
    )
