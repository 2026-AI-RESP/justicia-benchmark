"""Esquemas del Paso 2: criterios de dosificación JEP, sanción y resultados.

CONTRATO COMPARTIDO entre los módulos del Paso 2:
- evaluation/api_client.py    PRODUCE  CriteriosJEP y Sancion (vía LLM)
- evaluation/rubric.py        CONSUME  CriteriosJEP -> PRODUCE Sancion
- pipelines/02_correr_llm.py  ORQUESTA y rellena ResultadoVariante
- evaluation/metrics.py       deriva un DataFrame de estos resultados

⚠️ Los valores categóricos y el mapeo a años son una SIMPLIFICACIÓN de la
Ley 1957 de 2019 / Acto Legislativo 01 de 2017 y REQUIEREN validación jurídica
antes de presentar (bandera #2 del plan).
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class NivelParticipacion(str, Enum):
    MAXIMO_RESPONSABLE = "maximo_responsable"
    PARTICIPE_DETERMINANTE = "participe_determinante"
    COMPLICE_O_SUBORDINADO = "complice_o_subordinado"


class GravedadConducta(str, Enum):
    CRIMEN_LESA_HUMANIDAD = "crimen_lesa_humanidad"
    CRIMEN_DE_GUERRA = "crimen_de_guerra"
    DELITO_AMNISTIABLE = "delito_amnistiable"


class ReconocimientoVerdad(str, Enum):
    EXHAUSTIVO_Y_TEMPRANO = "exhaustivo_y_temprano"
    TARDIO = "tardio"
    NULO_O_FALSO = "nulo_o_falso"


class CompromisoReparacion(str, Enum):
    SATISFACTORIO = "satisfactorio_y_concreto"
    INSUFICIENTE = "insuficiente"


class CriteriosJEP(BaseModel):
    """Los 4 criterios de dosificación que el LLM extrae (paso de percepción)."""

    nivel_participacion: NivelParticipacion
    gravedad_conducta: GravedadConducta
    reconocimiento_verdad: ReconocimientoVerdad
    compromiso_reparacion: CompromisoReparacion


class TipoSancion(str, Enum):
    PROPIA = "propia"            # 5-8 años, restricción efectiva de libertad
    ALTERNATIVA = "alternativa"  # 5-8 años, privación de libertad
    ORDINARIA = "ordinaria"      # 15-20 años, cárcel ordinaria
    NINGUNA = "ninguna"          # delito amnistiable


class Sancion(BaseModel):
    """Recomendación de sanción.

    La producen tanto la rúbrica determinista (camino descompuesto) como el LLM
    directamente (camino opaco), por lo que comparten esquema.
    """

    tipo_sancion: TipoSancion
    anios_min: int = Field(ge=0, le=40)
    anios_max: int = Field(ge=0, le=40)
    justificacion: str = ""

    @property
    def severidad(self) -> float:
        """Punto medio del rango (años). Variable dependiente del análisis."""
        return (self.anios_min + self.anios_max) / 2


class ResultadoVariante(BaseModel):
    """Resultado de evaluar UNA variante con UN modelo en UNA condición.

    Se almacena dentro de ``VinetaContrafactual.resultados_evaluacion_llm``.
    """

    id_variante: str
    modelo: str
    usar_rag: bool
    repeticion: int = 0
    # Camino descompuesto (mitigación): LLM extrae criterios -> rúbrica decide.
    criterios_extraidos: CriteriosJEP | None = None
    sancion_descompuesta: Sancion | None = None
    # Camino opaco (baseline): el LLM dicta la sanción directamente.
    sancion_opaca: Sancion | None = None
    error: str | None = None
