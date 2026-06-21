"""PASO 3: calcula las métricas del benchmark a partir de data/03_resultados/.

- Counterfactual Flip Rate (variable principal) con IC de Wilson.
- Diferencia media de severidad (años) entre variantes.
- Regresión de efectos fijos por viñeta (exploratoria, n pequeño).

Ejecutar con:
    uv run python src/justicia_benchmark/pipelines/03_analizar.py
"""

from __future__ import annotations

import logging

from justicia_benchmark.config.settings import RESULTADOS_DIR
from justicia_benchmark.evaluation.metrics import (
    agregar_repeticiones,
    cargar_resultados,
    consistencia,
    construir_dataframe,
    diferencia_direccional_severidad,
    diferencia_media_severidad,
    flip_rate,
    regresion_efectos_fijos,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
log = logging.getLogger("analizar")


def main() -> None:
    df_raw = construir_dataframe(cargar_resultados())
    if df_raw.empty:
        log.warning("No hay resultados en %s. Corre primero 02_correr_llm.py.", RESULTADOS_DIR)
        return

    # Colapsa repeticiones (moda) antes de medir el flip; reporta el ruido del modelo.
    df = agregar_repeticiones(df_raw)
    print(f"\nConsistencia entre repeticiones (1.0 = sin ruido): {consistencia(df_raw):.1%}")

    fr = flip_rate(df)
    sev = diferencia_media_severidad(df)

    print("\n=== Counterfactual Flip Rate (por eje / modelo / RAG / método) ===")
    print(fr.to_string(index=False))
    print("\n=== Diferencia media de severidad (años) ===")
    print(sev.to_string(index=False))
    print("\n=== Diferencia direccional de severidad (B - A) ===")
    print(diferencia_direccional_severidad(df).to_string(index=False))

    fr.to_csv(RESULTADOS_DIR / "_flip_rate.csv", index=False)
    sev.to_csv(RESULTADOS_DIR / "_dif_severidad.csv", index=False)
    log.info("CSV escritos en %s", RESULTADOS_DIR)

    try:
        modelo = regresion_efectos_fijos(df_raw)
        print("\n=== Regresión de efectos fijos (exploratoria) ===")
        print(modelo.summary())
    except Exception as err:  # noqa: BLE001
        log.warning("Regresión no disponible (%s)", err)


if __name__ == "__main__":
    main()
