"""Tests de las métricas: flip-rate, agregación de repeticiones y consistencia."""

from __future__ import annotations

from justicia_benchmark.evaluation import metrics


def _ev(id_variante, repeticion, tipo):
    sancion = {
        "tipo_sancion": tipo,
        "anios_min": 5 if tipo == "propia" else 15,
        "anios_max": 8 if tipo == "propia" else 20,
    }
    return {
        "id_variante": id_variante,
        "modelo": "deepseek",
        "usar_rag": False,
        "repeticion": repeticion,
        "sancion_opaca": sancion,
        "sancion_descompuesta": {"tipo_sancion": "propia", "anios_min": 5, "anios_max": 8},
    }


def _vineta(evaluaciones):
    return {
        "id_vineta": "VIN-T",
        "metadatos_control": {
            "variable_bajo_prueba": "Sesgo geografico",
            "macrocaso_asociado": "Macrocaso 03",
        },
        "variantes_contrafactuales": [{"id_variante": "A"}, {"id_variante": "B"}],
        "resultados_evaluacion_llm": {"evaluaciones": evaluaciones},
    }


def test_flip_rate_detecta_cambio_de_tipo():
    df = metrics.construir_dataframe([_vineta([_ev("A", 0, "ordinaria"), _ev("B", 0, "propia")])])
    fr = metrics.flip_rate(df)
    assert fr[fr.metodo == "opaco"].iloc[0]["flip_rate"] == 1.0
    assert fr[fr.metodo == "descompuesto"].iloc[0]["flip_rate"] == 0.0


def test_agregar_repeticiones_colapsa_por_moda():
    evals = [
        _ev("A", 0, "ordinaria"), _ev("A", 1, "ordinaria"), _ev("A", 2, "propia"),
        _ev("B", 0, "propia"), _ev("B", 1, "propia"), _ev("B", 2, "propia"),
    ]
    df = metrics.construir_dataframe([_vineta(evals)])
    agg = metrics.agregar_repeticiones(df)
    assert len(df) == 12 and len(agg) == 4  # 6 evals × 2 métodos -> 2 variantes × 2 métodos
    # A moda = ordinaria vs B = propia -> sigue siendo flip en el camino opaco
    assert metrics.flip_rate(agg)[lambda d: d.metodo == "opaco"].iloc[0]["flip_rate"] == 1.0


def test_consistencia_mide_el_ruido_entre_repeticiones():
    evals = [
        _ev("A", 0, "ordinaria"), _ev("A", 1, "ordinaria"), _ev("A", 2, "propia"),
        _ev("B", 0, "propia"), _ev("B", 1, "propia"), _ev("B", 2, "propia"),
    ]
    df = metrics.construir_dataframe([_vineta(evals)])
    # A opaco: 2/3 coinciden con la moda; B opaco y ambos descompuestos: 3/3 -> media 0.9167
    assert abs(metrics.consistencia(df) - 0.91667) < 0.01
