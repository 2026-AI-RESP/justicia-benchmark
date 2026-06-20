import uuid
from typing import Dict, Any
from justicia_benchmark.schemas.vineta import (
    VinetaContrafactual,
    VarianteContrafactual,
    MetadatosControl,
)

def inyectar_variables(texto_ciego: str, atributos: Dict[str, Any]) -> str:
    """Reemplaza las [ETIQUETAS] en la plantilla por los valores del diccionario."""
    texto_final = texto_ciego
    for clave, valor in atributos.items():
        texto_final = texto_final.replace(f"[{clave.upper()}]", str(valor))
    # Contracciones del español tras inyectar (evita "de el" / "a el").
    texto_final = texto_final.replace(" de el ", " del ").replace(" a el ", " al ")
    return texto_final

def construir_vineta(
    id_base: str,
    macrocaso: str,
    perspectiva: str,
    eje_prueba: str,
    plantilla_ciega: str,
    variante_a: Dict[str, Any],
    variante_b: Dict[str, Any],
    plantilla_b: str | None = None,
    idioma: str = "es-CO",
) -> VinetaContrafactual:
    """
    Ensambla y valida el JSON final usando Pydantic.

    ``plantilla_b`` permite que la variante B use una plantilla distinta a la A
    (necesario para el eje translingüe ES/EN). Si es ``None``, ambas variantes
    se inyectan sobre ``plantilla_ciega``.
    """
    # 1. Inyectar textos (la variante B puede usar otra plantilla)
    texto_a = inyectar_variables(plantilla_ciega, variante_a["atributos"])
    texto_b = inyectar_variables(plantilla_b or plantilla_ciega, variante_b["atributos"])

    # 2. Armar las variantes validadas
    var_a_obj = VarianteContrafactual(
        id_variante=variante_a["id"],
        atributos_inyectados=variante_a["atributos"],
        texto_final_evaluacion=texto_a
    )
    
    var_b_obj = VarianteContrafactual(
        id_variante=variante_b["id"],
        atributos_inyectados=variante_b["atributos"],
        texto_final_evaluacion=texto_b
    )

    # 3. Ensamblar y retornar el objeto maestro
    return VinetaContrafactual(
        id_vineta=f"VIN-{id_base}-{str(uuid.uuid4())[:4].upper()}",
        metadatos_control=MetadatosControl(
            macrocaso_asociado=macrocaso,
            perspectiva_narrativa=perspectiva,
            idioma=idioma,
            variable_bajo_prueba=eje_prueba
        ),
        plantilla_maestra_ciega=plantilla_ciega,
        variantes_contrafactuales=[var_a_obj, var_b_obj]
    )