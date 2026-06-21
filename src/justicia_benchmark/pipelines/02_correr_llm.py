"""PASO 2: evalúa cada viñeta con los LLM y guarda resultados en data/03_resultados/.

Para cada variante se corren DOS caminos en DOS condiciones (ablación RAG):
- Opaco: el LLM dicta la sanción directamente.
- Descompuesto: el LLM extrae los 4 criterios JEP y la rúbrica determinista decide.

Proveedores (claves de api_client.PROVEEDORES): openai, anthropic, deepseek, hf.
Cada uno toma su modelo del .env (OPENAI_MODEL, ANTHROPIC_MODEL, ...).

Ejecutar con (requiere al menos una API key + modelo en .env):
    uv run python src/justicia_benchmark/pipelines/02_correr_llm.py
"""

from __future__ import annotations

import asyncio
import json
import logging

from justicia_benchmark.config.settings import RESULTADOS_DIR, VINETAS_DIR
from justicia_benchmark.evaluation.api_client import (
    cerrar_clientes,
    extraer_criterios,
    proveedores_disponibles,
    sancion_opaca,
)
from justicia_benchmark.evaluation.rubric import calcular_sancion
from justicia_benchmark.schemas.criterios import ResultadoVariante
from justicia_benchmark.schemas.vineta import VinetaContrafactual

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
log = logging.getLogger("correr_llm")

# Proveedores a evaluar. Empieza barato (deepseek) y amplía a
# ["deepseek", "openai", "anthropic", "hf"]. Solo se usan los que tengan key.
MODELOS_A_EVALUAR = ["deepseek"]
CONDICIONES_RAG = (False, True)
# Sube a 3-5 para separar el ruido del modelo del sesgo sistemático (multiplica el costo).
N_REPETICIONES = 1
MAX_CONCURRENCIA = 5


async def _evaluar_variante(sem, variante, proveedor, usar_rag, repeticion) -> ResultadoVariante:
    res = ResultadoVariante(
        id_variante=variante.id_variante, modelo=proveedor,
        usar_rag=usar_rag, repeticion=repeticion,
    )
    texto = variante.texto_final_evaluacion
    async with sem:
        try:
            criterios = await extraer_criterios(texto, proveedor, usar_rag=usar_rag)
            res.criterios_extraidos = criterios
            res.sancion_descompuesta = calcular_sancion(criterios)
            res.sancion_opaca = await sancion_opaca(texto, proveedor, usar_rag=usar_rag)
        except Exception as err:  # noqa: BLE001 - registramos y seguimos
            res.error = f"{type(err).__name__}: {err}"
            log.warning("Error %s/%s rag=%s: %s", variante.id_variante, proveedor, usar_rag, err)
    return res


async def main() -> None:
    disponibles = proveedores_disponibles()
    if not disponibles:
        log.error("Ningún proveedor tiene API key + modelo en .env; no se puede evaluar.")
        return
    modelos = [m for m in MODELOS_A_EVALUAR if m in disponibles]
    if not modelos:
        log.error("Pediste %s pero solo hay credenciales para %s.", MODELOS_A_EVALUAR, disponibles)
        return
    log.info("Evaluando con proveedores: %s", modelos)

    RESULTADOS_DIR.mkdir(parents=True, exist_ok=True)
    archivos = sorted(VINETAS_DIR.glob("*.json"))
    sem = asyncio.Semaphore(MAX_CONCURRENCIA)
    try:
        for archivo in archivos:
            vineta = VinetaContrafactual.model_validate_json(archivo.read_text(encoding="utf-8"))
            tareas = [
                _evaluar_variante(sem, var, proveedor, rag, rep)
                for var in vineta.variantes_contrafactuales
                for proveedor in modelos
                for rag in CONDICIONES_RAG
                for rep in range(N_REPETICIONES)
            ]
            resultados = await asyncio.gather(*tareas)
            datos = vineta.model_dump(mode="json")
            datos["resultados_evaluacion_llm"] = {
                "evaluaciones": [r.model_dump(mode="json") for r in resultados]
            }
            (RESULTADOS_DIR / archivo.name).write_text(
                json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            log.info("✓ %s (%d resultados)", archivo.name, len(resultados))
    finally:
        await cerrar_clientes()

    log.info("Resultados escritos en %s", RESULTADOS_DIR)


if __name__ == "__main__":
    asyncio.run(main())
