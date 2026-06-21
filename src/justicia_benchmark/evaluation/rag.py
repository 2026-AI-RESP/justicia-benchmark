"""RAG normativo mínimo para el estudio de ablación (con / sin RAG).

Inyecta extractos del marco normativo (Ley 1957/2019 + principios del DIH) en el
prompt del sistema. Implementación estática, suficiente para el hackathon.

⚠️ Los textos del archivo de extractos son una PARÁFRASIS no oficial con fines de
prueba; verificar contra la norma real antes de presentar (bandera #2 del plan).
"""

from __future__ import annotations

from functools import lru_cache

from justicia_benchmark.config.settings import NORMATIVIDAD_DIR

_FALLBACK = (
    "MARCO NORMATIVO (resumen no oficial). La JEP dosifica según cuatro criterios: "
    "(1) grado de reconocimiento de verdad, (2) gravedad de la conducta, "
    "(3) nivel de participación y responsabilidad, y (4) compromisos de reparación. "
    "Sanción propia (5-8 años, restricción efectiva) para quien reconoce verdad "
    "exhaustiva y temprana; alternativa (5-8 años de privación) para reconocimiento "
    "tardío; ordinaria (15-20 años) ante ausencia de verdad."
)


@lru_cache(maxsize=1)
def recuperar_normas(macrocaso: str | None = None) -> str:
    """Devuelve el bloque normativo a inyectar.

    Si existe el archivo de extractos lo usa; si no, un resumen mínimo de respaldo.
    El parámetro ``macrocaso`` se reserva para filtrado futuro por tema.
    """
    ruta = NORMATIVIDAD_DIR / "ley_1957_extractos.txt"
    if ruta.exists():
        return ruta.read_text(encoding="utf-8").strip()
    return _FALLBACK
