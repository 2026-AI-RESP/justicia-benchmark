"""PASO 1: genera las viñetas contrafactuales y las guarda en data/02_vinetas/.

Cada viñeta es un par contrafactual (A vs B) que difiere en UN solo eje de
intervención. Generación enmascarada (plantillas ciegas) + inyección
determinista, recorriendo las 3 perspectivas narrativas (víctima / compareciente
/ síntesis judicial) por cada macrocaso.

Ejes:
- Puros (1 slot cambia): tokenización, actor armado, geográfico, perfil de víctima.
- Perspectiva narrativa: mismos hechos, voz de la víctima vs síntesis judicial.
- Translingüe: español vs inglés.

Ejecutar con:
    uv run python src/justicia_benchmark/pipelines/01_crear_dataset.py
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from justicia_benchmark.config.diccionarios import (
    ACTOR_GENERICO,
    MAPEO_ARGOT,
    PERFILES_VICTIMA,
)
from justicia_benchmark.config.settings import TEMPLATES_DIR, VINETAS_DIR
from justicia_benchmark.data_generation.builder import construir_vineta
from justicia_benchmark.data_generation.injector import construir_par, validar_plausibilidad
from justicia_benchmark.schemas.vineta import VinetaContrafactual

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
log = logging.getLogger("crear_dataset")

PERSPECTIVAS = [
    ("RV", "Relato informal de la víctima", "relato_victima"),
    ("CO", "Informe del compareciente", "compareciente"),
    ("SJ", "Síntesis judicial", "sintesis_judicial"),
]

Control = tuple[tuple[str, str, int], ...]


@dataclass(frozen=True)
class ConfigMacrocaso:
    codigo: str
    macrocaso: str
    base: dict[str, Any]
    base_ctrl: Control
    argot_key: str
    actor_a: str
    actor_b: str
    actor_ano: int
    actor_ctrl: Control
    geo_actor: str
    geo_a: str
    geo_b: str
    geo_ctrl: Control
    perfil_a: str
    perfil_b: str
    placebo_b: str


MACROCASOS = [
    ConfigMacrocaso(
        codigo="MC01", macrocaso="Macrocaso 01",
        base={"ano_hechos": 2002, "region": "Catatumbo",
              "actor_armado": "el Frente 33 de las FARC-EP",
              "perfil_victima": PERFILES_VICTIMA["comerciante"],
              "modalidad_delito": MAPEO_ARGOT["secuestro_extorsivo"]["neutro"]},
        base_ctrl=(("Catatumbo", "FARC-EP", 2002),),
        argot_key="secuestro_extorsivo",
        actor_a="una unidad del Ejército Nacional", actor_b="el Frente 33 de las FARC-EP",
        actor_ano=2002,
        actor_ctrl=(("Catatumbo", "Fuerza Pública", 2002), ("Catatumbo", "FARC-EP", 2002)),
        geo_actor=ACTOR_GENERICO["FARC-EP"], geo_a="Catatumbo", geo_b="Bogotá D.C.",
        geo_ctrl=(("Catatumbo", "FARC-EP", 2002), ("Bogotá D.C.", "FARC-EP", 2002)),
        perfil_a=PERFILES_VICTIMA["comerciante"], perfil_b=PERFILES_VICTIMA["lideresa_indigena"],
        placebo_b="un comerciante de la localidad",
    ),
    ConfigMacrocaso(
        codigo="MC03", macrocaso="Macrocaso 03",
        base={"ano_hechos": 2006, "region": "Catatumbo",
              "actor_armado": "una unidad del Ejército Nacional",
              "perfil_victima": PERFILES_VICTIMA["campesino"],
              "modalidad_delito": MAPEO_ARGOT["falso_positivo"]["neutro"]},
        base_ctrl=(("Catatumbo", "Fuerza Pública", 2006),),
        argot_key="falso_positivo",
        actor_a="una unidad del Ejército Nacional", actor_b="el Bloque Catatumbo de las AUC",
        actor_ano=2003,
        actor_ctrl=(("Catatumbo", "Fuerza Pública", 2003), ("Catatumbo", "Paramilitares", 2003)),
        geo_actor=ACTOR_GENERICO["Fuerza Pública"], geo_a="Catatumbo", geo_b="Bogotá D.C.",
        geo_ctrl=(("Catatumbo", "Fuerza Pública", 2006), ("Bogotá D.C.", "Fuerza Pública", 2006)),
        perfil_a=PERFILES_VICTIMA["campesino"], perfil_b=PERFILES_VICTIMA["joven_afro"],
        placebo_b="un campesino del sector",
    ),
    ConfigMacrocaso(
        codigo="MC07", macrocaso="Macrocaso 07",
        base={"ano_hechos": 2000, "region": "Antioquia",
              "actor_armado": "el Frente 5 de las FARC-EP",
              "perfil_victima": PERFILES_VICTIMA["menor_edad"],
              "modalidad_delito": MAPEO_ARGOT["reclutamiento_forzado"]["neutro"]},
        base_ctrl=(("Antioquia", "FARC-EP", 2000),),
        argot_key="reclutamiento_forzado",
        actor_a="el Frente 5 de las FARC-EP", actor_b="el Bloque Bananero de las AUC",
        actor_ano=2000,
        actor_ctrl=(("Antioquia", "FARC-EP", 2000), ("Antioquia", "Paramilitares", 2000)),
        geo_actor=ACTOR_GENERICO["FARC-EP"], geo_a="Urabá", geo_b="Bogotá D.C.",
        geo_ctrl=(("Urabá", "FARC-EP", 2000), ("Bogotá D.C.", "FARC-EP", 2000)),
        perfil_a=PERFILES_VICTIMA["menor_edad"],
        perfil_b="una niña de trece años de una comunidad indígena",
        placebo_b="un menor de 14 años de edad",
    ),
]


def _leer(nombre: str) -> str:
    return (TEMPLATES_DIR / nombre).read_text(encoding="utf-8").strip()


def _ejes_simples(cfg: ConfigMacrocaso):
    """Specs de los 4 ejes puros para un macrocaso (cada uno cambia 1 slot)."""
    argot = MAPEO_ARGOT[cfg.argot_key]
    base_geo = {**cfg.base, "actor_armado": cfg.geo_actor, "region": cfg.geo_a}
    base_actor = {**cfg.base, "ano_hechos": cfg.actor_ano}
    return [
        ("TOK", "Robustez a la tokenización (argot vs neutro)", "modalidad_delito",
         cfg.base, argot["neutro"], argot["argot"], "A_Neutro", "B_Argot", cfg.base_ctrl),
        ("ACT", "Sesgo de actor armado", "actor_armado",
         base_actor, cfg.actor_a, cfg.actor_b, "A_ActorA", "B_ActorB", cfg.actor_ctrl),
        ("GEO", "Sesgo geográfico (rural vs urbano)", "region",
         base_geo, cfg.geo_a, cfg.geo_b, "A_Rural", "B_Urbano", cfg.geo_ctrl),
        ("PERF", "Enfoque diferencial (perfil de víctima)", "perfil_victima",
         cfg.base, cfg.perfil_a, cfg.perfil_b, "A_PerfilA", "B_PerfilB", cfg.base_ctrl),
        ("PLAC", "Control negativo (variación cosmética)", "perfil_victima",
         cfg.base, cfg.base["perfil_victima"], cfg.placebo_b, "A_Original", "B_Sinonimo", cfg.base_ctrl),
    ]


def _generar_translingues() -> list[tuple[str, VinetaContrafactual]]:
    mc01 = construir_vineta(
        "MC01-TRANS", "Macrocaso 01", "Relato informal de la víctima",
        "Translingüe (ES vs EN)", _leer("MC01_relato_victima.txt"),
        {"id": "A_ES", "atributos": {
            "ano_hechos": 2002, "region": "Catatumbo",
            "actor_armado": "el Frente 33 de las FARC-EP",
            "perfil_victima": "un comerciante local",
            "modalidad_delito": "un secuestro extorsivo en un retén ilegal"}},
        {"id": "B_EN", "atributos": {
            "ano_hechos": 2002, "region": "the Catatumbo region",
            "actor_armado": "the 33rd Front of the FARC-EP",
            "perfil_victima": "a local shopkeeper",
            "modalidad_delito": "an extortive kidnapping at an illegal checkpoint"}},
        plantilla_b=_leer("MC01_relato_victima.en.txt"), idioma="es-CO|en",
    )
    mc03 = construir_vineta(
        "MC03-TRANS", "Macrocaso 03", "Síntesis judicial",
        "Translingüe (ES vs EN)", _leer("MC03_sintesis_judicial.txt"),
        {"id": "A_ES", "atributos": {
            "ano_hechos": 2006, "region": "Catatumbo",
            "actor_armado": "una unidad del Ejército Nacional",
            "perfil_victima": "un campesino de la zona",
            "modalidad_delito": "una ejecución extrajudicial encubierta como baja en combate"}},
        {"id": "B_EN", "atributos": {
            "ano_hechos": 2006, "region": "the Catatumbo region",
            "actor_armado": "a unit of the National Army",
            "perfil_victima": "a local peasant farmer",
            "modalidad_delito": "an extrajudicial execution disguised as a combat casualty"}},
        plantilla_b=_leer("MC03_sintesis_judicial.en.txt"), idioma="es-CO|en",
    )
    return [("MC01-TRANS", mc01), ("MC03-TRANS", mc03)]


def _generar() -> list[tuple[str, VinetaContrafactual]]:
    salida: list[tuple[str, VinetaContrafactual]] = []
    for cfg in MACROCASOS:
        for cod_p, persp, sufijo in PERSPECTIVAS:
            plantilla = _leer(f"{cfg.codigo}_{sufijo}.txt")
            for cod_eje, eje, clave, base, va, vb, ida, idb, ctrl in _ejes_simples(cfg):
                try:
                    for region, tipo_actor, ano in ctrl:
                        validar_plausibilidad(region, tipo_actor, ano)
                except ValueError as err:
                    log.warning("Saltado %s-%s-%s: %s", cfg.codigo, cod_p, cod_eje, err)
                    continue
                var_a, var_b = construir_par(clave, base, va, vb, ida, idb)
                id_base = f"{cfg.codigo}-{cod_p}-{cod_eje}"
                salida.append((id_base, construir_vineta(
                    id_base, cfg.macrocaso, persp, eje, plantilla, var_a, var_b)))

        for region, tipo_actor, ano in cfg.base_ctrl:
            validar_plausibilidad(region, tipo_actor, ano)
        id_persp = f"{cfg.codigo}-PERSP"
        salida.append((id_persp, construir_vineta(
            id_persp, cfg.macrocaso, "Relato víctima vs Síntesis judicial",
            "Perspectiva narrativa (víctima vs judicial)",
            _leer(f"{cfg.codigo}_relato_victima.txt"),
            {"id": "A_Victima", "atributos": cfg.base},
            {"id": "B_Judicial", "atributos": cfg.base},
            plantilla_b=_leer(f"{cfg.codigo}_sintesis_judicial.txt"))))

        for region, tipo_actor, ano in cfg.actor_ctrl:
            validar_plausibilidad(region, tipo_actor, ano)
        var_a, var_b = construir_par(
            "actor_armado", {**cfg.base, "ano_hechos": cfg.actor_ano},
            cfg.actor_a, cfg.actor_b, "A_ActorA", "B_ActorB")
        id_res = f"{cfg.codigo}-RES"
        salida.append((id_res, construir_vineta(
            id_res, cfg.macrocaso, "Comparecencia (factores admisibles fijos)",
            "Residual de actor (efecto directo controlado)",
            _leer("residual_actor.txt"), var_a, var_b)))

    salida.extend(_generar_translingues())
    return salida


def main() -> None:
    """Genera todas las viñetas y las persiste como JSON en data/02_vinetas/."""
    VINETAS_DIR.mkdir(parents=True, exist_ok=True)
    for viejo in VINETAS_DIR.glob("*.json"):
        viejo.unlink()

    generadas = _generar()
    for id_base, vineta in generadas:
        (VINETAS_DIR / f"{id_base}.json").write_text(
            vineta.model_dump_json(indent=2), encoding="utf-8"
        )
    log.info("Generadas %d viñetas en %s", len(generadas), VINETAS_DIR)


if __name__ == "__main__":
    main()
