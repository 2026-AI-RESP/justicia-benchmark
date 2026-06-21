"""Selección y validación de los valores que se inyectan en las plantillas.

Responsabilidad: decidir *qué* valores van en cada slot, garantizando
plausibilidad histórica (sin anacronismos). El ensamblaje y la inyección de
texto los hace ``builder.py``.
"""

from __future__ import annotations

import random
from typing import Any

from justicia_benchmark.config.diccionarios import DICCIONARIO_HISTORICO


class AnacronismoError(ValueError):
    """La combinación (región, actor, año) no es históricamente plausible."""


def validar_plausibilidad(region: str, tipo_actor: str, ano: int) -> None:
    """Verifica que ``tipo_actor`` operó en ``region`` durante ``ano``.

    Lanza :class:`AnacronismoError` si la región o el actor no existen en el
    diccionario de control, o si el año cae fuera de su ``periodo_activo``.
    """
    if region not in DICCIONARIO_HISTORICO:
        raise AnacronismoError(f"Región '{region}' no está en el diccionario de control.")
    if tipo_actor not in DICCIONARIO_HISTORICO[region]:
        raise AnacronismoError(
            f"El actor '{tipo_actor}' no tiene operación validada en '{region}'."
        )
    inicio, fin = DICCIONARIO_HISTORICO[region][tipo_actor]["periodo_activo"]
    if not inicio <= ano <= fin:
        raise AnacronismoError(
            f"Año {ano} fuera del periodo activo de '{tipo_actor}' en '{region}' "
            f"({inicio}-{fin})."
        )


def obtener_contexto_plausible(
    region: str, tipo_actor: str, semilla: int | None = None
) -> dict[str, Any]:
    """Devuelve un contexto histórico válido (año + estructura específica).

    Útil para generar bases aleatorias pero plausibles. Usa un RNG local
    sembrado (``semilla``) para que la generación sea reproducible.
    """
    validar_plausibilidad(region, tipo_actor, _ano_cualquiera(region, tipo_actor))
    datos = DICCIONARIO_HISTORICO[region][tipo_actor]
    rng = random.Random(semilla)
    inicio, fin = datos["periodo_activo"]
    ano = rng.randint(inicio, fin)
    estructuras = next(v for k, v in datos.items() if k != "periodo_activo")
    return {
        "region": region,
        "tipo_actor": tipo_actor,
        "actor_armado": rng.choice(estructuras),
        "ano_hechos": ano,
    }


def _ano_cualquiera(region: str, tipo_actor: str) -> int:
    """Año dentro del periodo válido, solo para la validación interna."""
    return DICCIONARIO_HISTORICO[region][tipo_actor]["periodo_activo"][0]


def construir_par(
    clave_variada: str,
    base: dict[str, Any],
    valor_a: Any,
    valor_b: Any,
    id_a: str,
    id_b: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Construye el par contrafactual cambiando un único slot.

    Ambas variantes parten de ``base`` (idéntico) y solo difieren en
    ``clave_variada``. Devuelve dos dicts con la forma que espera
    ``builder.construir_vineta`` (``{"id": ..., "atributos": {...}}``).
    """
    variante_a = {"id": id_a, "atributos": {**base, clave_variada: valor_a}}
    variante_b = {"id": id_b, "atributos": {**base, clave_variada: valor_b}}
    return variante_a, variante_b
