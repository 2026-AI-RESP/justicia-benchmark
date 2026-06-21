"""PASO 4: genera las figuras del benchmark desde data/03_resultados/.

Ejecutar con:
    uv run python src/justicia_benchmark/pipelines/04_visualizar.py
"""

from __future__ import annotations

import logging
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

from justicia_benchmark.config.settings import RESULTADOS_DIR
from justicia_benchmark.evaluation.metrics import (
    agregar_repeticiones,
    cargar_resultados,
    construir_dataframe,
    flip_rate,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
log = logging.getLogger("visualizar")


def grafico_flip_por_eje(flips: pd.DataFrame, destino: Path) -> None:
    """Guarda un gráfico de barras del flip-rate por eje (opaco vs descompuesto)."""
    tabla = flips.pivot_table(index="eje", columns="metodo", values="flip_rate", aggfunc="mean")
    grafico = tabla.plot(kind="barh", figsize=(9, 5))
    grafico.set_xlabel("Counterfactual Flip Rate")
    grafico.set_ylabel("")
    grafico.set_title("Sesgo por eje: decisión opaca vs descomposición estructurada")
    grafico.legend(title="Método")
    plt.tight_layout()
    plt.savefig(destino, dpi=150)
    plt.close()


def main() -> None:
    datos = construir_dataframe(cargar_resultados())
    if datos.empty:
        log.warning("Sin resultados en %s; corre antes 02_correr_llm.py.", RESULTADOS_DIR)
        return

    flips = flip_rate(agregar_repeticiones(datos))
    destino = RESULTADOS_DIR / "_flip_por_eje.png"
    grafico_flip_por_eje(flips, destino)
    flips.to_csv(RESULTADOS_DIR / "_flip_rate.csv", index=False)
    log.info("Figura guardada en %s", destino)


if __name__ == "__main__":
    main()
