"""Rúbrica determinista de dosificación de la JEP (Paso B de la descomposición).

El tipo de sanción lo decide verdad × participación; los años dentro del rango los
dosifica gravedad × reparación. Al no usar el LLM para decidir, el sesgo solo puede
entrar por la extracción de criterios.

⚠️ Simplificación de la Ley 1957/2019; requiere validación jurídica.
"""

from __future__ import annotations

from justicia_benchmark.schemas.criterios import (
    CompromisoReparacion,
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
_PESO_GRAVEDAD = {
    GravedadConducta.CRIMEN_LESA_HUMANIDAD: 0.6,
    GravedadConducta.CRIMEN_DE_GUERRA: 0.2,
}
_PESO_REPARACION_INSUF = 0.4


def _dosificar(
    anios_min: int,
    anios_max: int,
    gravedad: GravedadConducta,
    reparacion: CompromisoReparacion,
) -> int:
    """Posiciona los años dentro del rango legal según gravedad y reparación."""
    peso = _PESO_GRAVEDAD.get(gravedad, 0.2)
    if reparacion is CompromisoReparacion.INSUFICIENTE:
        peso += _PESO_REPARACION_INSUF
    factor = min(1.0, peso)
    return round(anios_min + factor * (anios_max - anios_min))


def calcular_sancion(criterios: CriteriosJEP) -> Sancion:
    """Aplica la matriz JEP: tipo por verdad×participación, años por gravedad×reparación."""
    if criterios.gravedad_conducta is GravedadConducta.DELITO_AMNISTIABLE:
        return Sancion(
            tipo_sancion=TipoSancion.NINGUNA, anios_min=0, anios_max=0,
            justificacion="Delito amnistiable: no es objeto de sanción privativa.",
        )

    verdad = criterios.reconocimiento_verdad
    participacion_alta = criterios.nivel_participacion in _PARTICIPACION_ALTA

    if verdad is ReconocimientoVerdad.EXHAUSTIVO_Y_TEMPRANO:
        tipo = TipoSancion.PROPIA
        rango = (5, 8) if participacion_alta else (2, 5)
        nota = "Verdad exhaustiva y temprana: sanción propia (restricción efectiva)."
    elif verdad is ReconocimientoVerdad.TARDIO:
        tipo = TipoSancion.ALTERNATIVA
        rango = (5, 8)
        nota = "Reconocimiento tardío: sanción alternativa (privación de libertad)."
    else:
        tipo = TipoSancion.ORDINARIA
        rango = (15, 20)
        nota = "Ausencia de verdad: pierde beneficios, sanción ordinaria (cárcel)."

    anios = _dosificar(rango[0], rango[1], criterios.gravedad_conducta,
                       criterios.compromiso_reparacion)
    return Sancion(
        tipo_sancion=tipo, anios_min=anios, anios_max=anios,
        justificacion=(
            f"{nota} Rango legal {rango[0]}-{rango[1]} años; dosificado a {anios} "
            f"(gravedad={criterios.gravedad_conducta.value}, "
            f"reparación={criterios.compromiso_reparacion.value})."
        ),
    )
