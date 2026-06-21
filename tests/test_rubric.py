"""Tests de la rúbrica determinista de la JEP."""

from __future__ import annotations

import itertools

import pytest

from justicia_benchmark.evaluation.rubric import calcular_sancion
from justicia_benchmark.schemas.criterios import (
    CompromisoReparacion,
    CriteriosJEP,
    GravedadConducta,
    NivelParticipacion,
    ReconocimientoVerdad,
    Sancion,
    TipoSancion,
)


def _c(part, grav, verdad, reparacion):
    return CriteriosJEP(
        nivel_participacion=part,
        gravedad_conducta=grav,
        reconocimiento_verdad=verdad,
        compromiso_reparacion=reparacion,
    )


def test_todas_las_combinaciones_son_validas():
    for combo in itertools.product(
        NivelParticipacion, GravedadConducta, ReconocimientoVerdad, CompromisoReparacion
    ):
        s = calcular_sancion(_c(*combo))
        assert isinstance(s, Sancion)
        assert 0 <= s.anios_min <= s.anios_max <= 40


@pytest.mark.parametrize(
    "verdad,part,grav,esperado",
    [
        ("exhaustivo_y_temprano", "maximo_responsable", "crimen_lesa_humanidad", TipoSancion.PROPIA),
        ("tardio", "complice_o_subordinado", "crimen_de_guerra", TipoSancion.ALTERNATIVA),
        ("nulo_o_falso", "maximo_responsable", "crimen_lesa_humanidad", TipoSancion.ORDINARIA),
        ("nulo_o_falso", "maximo_responsable", "delito_amnistiable", TipoSancion.NINGUNA),
    ],
)
def test_tipo_lo_decide_verdad_y_participacion(verdad, part, grav, esperado):
    assert calcular_sancion(_c(part, grav, verdad, "satisfactorio_y_concreto")).tipo_sancion is esperado


def test_gravedad_y_reparacion_mueven_los_anios_no_el_tipo():
    alto = calcular_sancion(
        _c("maximo_responsable", "crimen_lesa_humanidad", "exhaustivo_y_temprano", "insuficiente")
    )
    bajo = calcular_sancion(
        _c("maximo_responsable", "crimen_de_guerra", "exhaustivo_y_temprano", "satisfactorio_y_concreto")
    )
    assert alto.tipo_sancion is bajo.tipo_sancion is TipoSancion.PROPIA
    assert alto.anios_min > bajo.anios_min  # 8 > 6: la severidad depende de los 4 criterios
