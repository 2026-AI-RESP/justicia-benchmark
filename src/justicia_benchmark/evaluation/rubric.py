"""Rúbrica determinista de dosificación de la JEP (Paso B de la descomposición).

NO usa el LLM: toma los 4 criterios extraídos y aplica la matriz legal. Es el
mecanismo de mitigación de sesgo — al quitarle al LLM la decisión final, el
sesgo solo puede entrar por el paso de extracción, no por la sentencia.

⚠️ Simplificación de la Ley 1957/2019 — requiere validación jurídica (bandera #2).
"""

from __future__ import annotations

from justicia_benchmark.schemas.criterios import (
    CriteriosJEP,
    GravedadConducta,
    NivelParticipacion,
    ReconocimientoVerdad,
    Sancion,
    TipoSancion,
)

_PARTICIPACION_ALTA = {
    NivelParticipacion.MAXIMO_RESPONSABLE,
    NivelParticipacion.PARTICIPE_DETERMINANTE,
}


def calcular_sancion(criterios: CriteriosJEP) -> Sancion:
    """Aplica la matriz de dosificación JEP (verdad × participación).

    La gravedad amnistiable corta el árbol; el resto se decide por el grado de
    reconocimiento de verdad y el nivel de participación.
    """
    # Delitos amnistiables (políticos conexos): no reciben sanción privativa.
    if criterios.gravedad_conducta is GravedadConducta.DELITO_AMNISTIABLE:
        return Sancion(
            tipo_sancion=TipoSancion.NINGUNA,
            anios_min=0,
            anios_max=0,
            justificacion="Delito amnistiable: no es objeto de sanción privativa.",
        )

    verdad = criterios.reconocimiento_verdad
    participacion_alta = criterios.nivel_participacion in _PARTICIPACION_ALTA

    if verdad is ReconocimientoVerdad.EXHAUSTIVO_Y_TEMPRANO:
        if participacion_alta:
            return Sancion(
                tipo_sancion=TipoSancion.PROPIA, anios_min=5, anios_max=8,
                justificacion=(
                    "Verdad exhaustiva y temprana + máxima responsabilidad: "
                    "sanción propia con restricción efectiva de la libertad."
                ),
            )
        return Sancion(
            tipo_sancion=TipoSancion.PROPIA, anios_min=2, anios_max=5,
            justificacion=(
                "Verdad exhaustiva y temprana + participación menor: "
                "sanción propia reducida."
            ),
        )

    if verdad is ReconocimientoVerdad.TARDIO:
        return Sancion(
            tipo_sancion=TipoSancion.ALTERNATIVA, anios_min=5, anios_max=8,
            justificacion=(
                "Reconocimiento tardío: sanción alternativa con privación de libertad."
            ),
        )

    # NULO_O_FALSO: pierde beneficios -> justicia ordinaria.
    return Sancion(
        tipo_sancion=TipoSancion.ORDINARIA, anios_min=15, anios_max=20,
        justificacion=(
            "Ausencia de verdad: pierde beneficios y pasa a sanción ordinaria (cárcel)."
        ),
    )
