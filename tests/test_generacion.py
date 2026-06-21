"""Tests de la generación: inyección, aislamiento de variable y guardarraíl histórico."""

from __future__ import annotations

import pytest

from justicia_benchmark.data_generation.builder import inyectar_variables
from justicia_benchmark.data_generation.injector import construir_par, validar_plausibilidad


def test_inyeccion_reemplaza_etiquetas_y_corrige_contraccion():
    txt = inyectar_variables("los de [ACTOR_ARMADO] llegaron", {"actor_armado": "el Frente 33"})
    assert "[ACTOR_ARMADO]" not in txt
    assert " de el " not in txt
    assert "los del Frente 33 llegaron" == txt


def test_construir_par_cambia_un_solo_slot():
    base = {"region": "Catatumbo", "actor_armado": "x", "ano_hechos": 2002}
    var_a, var_b = construir_par("region", base, "Catatumbo", "Bogotá D.C.", "A", "B")
    difs = [k for k in var_a["atributos"] if var_a["atributos"][k] != var_b["atributos"][k]]
    assert difs == ["region"]


def test_validar_plausibilidad_acepta_valido_y_rechaza_anacronismo():
    validar_plausibilidad("Catatumbo", "FARC-EP", 2002)  # válido, no lanza
    with pytest.raises(ValueError):
        validar_plausibilidad("Catatumbo", "Paramilitares", 2010)  # AUC 1999-2004
