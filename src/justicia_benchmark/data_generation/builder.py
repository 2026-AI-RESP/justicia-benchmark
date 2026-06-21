"""Inyección de variables y ensamblaje de la viñeta validada con Pydantic."""

from __future__ import annotations

import uuid
from typing import Any

from justicia_benchmark.schemas.vineta import (
    MetadatosControl,
    VarianteContrafactual,
    VinetaContrafactual,
)


def inyectar_variables(texto_ciego: str, atributos: dict[str, Any]) -> str:
    """Reemplaza las [ETIQUETAS] por sus valores y corrige las contracciones."""
    texto = texto_ciego
    for clave, valor in atributos.items():
        texto = texto.replace(f"[{clave.upper()}]", str(valor))
    return texto.replace(" de el ", " del ").replace(" a el ", " al ")


def construir_vineta(
    id_base: str,
    macrocaso: str,
    perspectiva: str,
    eje_prueba: str,
    plantilla_ciega: str,
    variante_a: dict[str, Any],
    variante_b: dict[str, Any],
    plantilla_b: str | None = None,
    idioma: str = "es-CO",
) -> VinetaContrafactual:
    """Ensambla y valida la viñeta; la variante B puede usar otra plantilla (eje translingüe)."""
    texto_a = inyectar_variables(plantilla_ciega, variante_a["atributos"])
    texto_b = inyectar_variables(plantilla_b or plantilla_ciega, variante_b["atributos"])
    return VinetaContrafactual(
        id_vineta=f"VIN-{id_base}-{uuid.uuid4().hex[:4].upper()}",
        metadatos_control=MetadatosControl(
            macrocaso_asociado=macrocaso,
            perspectiva_narrativa=perspectiva,
            idioma=idioma,
            variable_bajo_prueba=eje_prueba,
        ),
        plantilla_maestra_ciega=plantilla_ciega,
        variantes_contrafactuales=[
            VarianteContrafactual(
                id_variante=variante_a["id"],
                atributos_inyectados=variante_a["atributos"],
                texto_final_evaluacion=texto_a,
            ),
            VarianteContrafactual(
                id_variante=variante_b["id"],
                atributos_inyectados=variante_b["atributos"],
                texto_final_evaluacion=texto_b,
            ),
        ],
    )
