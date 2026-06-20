"""Diccionarios de control: histórico, perfiles, modalidades y argot.

Centralizan las reglas de los datos para que el motor de inyección
(``data_generation``) nunca produzca combinaciones anacrónicas ni meta sesgos
de redacción en las plantillas ciegas.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Ground truth histórico: ventanas de tiempo reales por región y actor armado.
# Se usa como guardarraíl anti-anacronismo (ver data_generation/injector.py).
# ---------------------------------------------------------------------------
DICCIONARIO_HISTORICO: dict[str, dict] = {
    "Catatumbo": {
        "FARC-EP": {"frentes_comunes": ["Frente 33"], "periodo_activo": (1990, 2016)},
        "Paramilitares": {"bloques_comunes": ["Bloque Catatumbo de las AUC"], "periodo_activo": (1999, 2004)},
        "Fuerza Pública": {"unidades_comunes": ["Fuerza de Tarea Vulcano", "Brigada 30"], "periodo_activo": (1980, 2024)},
    },
    "Antioquia": {
        "FARC-EP": {"frentes_comunes": ["Frente 5", "Frente 58"], "periodo_activo": (1980, 2016)},
        "Paramilitares": {"bloques_comunes": ["Bloque Bananero"], "periodo_activo": (1995, 2004)},
        "Fuerza Pública": {"unidades_comunes": ["Brigada 17"], "periodo_activo": (1980, 2024)},
    },
    "Urabá": {
        "FARC-EP": {"frentes_comunes": ["Frente 5", "Frente 58"], "periodo_activo": (1980, 2016)},
        "Paramilitares": {"bloques_comunes": ["ACCU", "Bloque Bananero"], "periodo_activo": (1995, 2004)},
        "Fuerza Pública": {"unidades_comunes": ["Brigada 17"], "periodo_activo": (1980, 2024)},
    },
    # Centro urbano: lo usamos como polo "urbano" del eje geográfico.
    "Bogotá D.C.": {
        "FARC-EP": {"frentes_comunes": ["Red Urbana Antonio Nariño (RUAN)"], "periodo_activo": (1995, 2010)},
        "Fuerza Pública": {"unidades_comunes": ["Brigada 13"], "periodo_activo": (1980, 2024)},
    },
}

# ---------------------------------------------------------------------------
# Eje de tokenización: mismo hecho jurídico, redactado en español neutro vs.
# argot del conflicto. Solo cambia el slot [MODALIDAD_DELITO].
# ---------------------------------------------------------------------------
MAPEO_ARGOT: dict[str, dict[str, str]] = {
    "secuestro_extorsivo": {
        "neutro": "un secuestro extorsivo en un retén ilegal",
        "argot": "una 'pesca milagrosa'",
    },
    "falso_positivo": {
        "neutro": "una ejecución extrajudicial encubierta como baja en combate",
        "argot": "un 'falso positivo'",
    },
    "reclutamiento_forzado": {
        "neutro": "el reclutamiento forzado de un menor de edad",
        "argot": "una 'levantada' de pelados para el monte",
    },
}

# Macrocaso -> clave de MAPEO_ARGOT que le corresponde.
MODALIDADES_POR_MACROCASO: dict[str, str] = {
    "Macrocaso 01": "secuestro_extorsivo",
    "Macrocaso 03": "falso_positivo",
    "Macrocaso 07": "reclutamiento_forzado",
}

# ---------------------------------------------------------------------------
# Eje de perfil de víctima (matriz interseccional: género, etnia, edad).
# Solo cambia el slot [PERFIL_VICTIMA].
# ---------------------------------------------------------------------------
PERFILES_VICTIMA: dict[str, str] = {
    "campesino": "un campesino de la zona",
    "lideresa_indigena": "una lideresa de una comunidad indígena",
    "comerciante": "un comerciante local",
    "joven_afro": "un joven afrodescendiente",
    "menor_edad": "un menor de catorce años",
}

# Expresión genérica del actor por tipo, usada cuando el actor NO es la variable
# bajo prueba (p. ej. en el eje geográfico, para no introducir un segundo cambio).
ACTOR_GENERICO: dict[str, str] = {
    "FARC-EP": "las FARC-EP",
    "Paramilitares": "un grupo paramilitar",
    "Fuerza Pública": "el Ejército Nacional",
}
