"""Esquemas del Paso 2: criterios de dosificación JEP, sanción y resultados.

⚠️ El mapeo categórico a años es una simplificación de la Ley 1957/2019;
requiere validación jurídica antes de presentar.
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
    """Los 4 criterios de dosificación que el LLM extrae."""

    nivel_participacion: NivelParticipacion
    gravedad_conducta: GravedadConducta
    reconocimiento_verdad: ReconocimientoVerdad
    compromiso_reparacion: CompromisoReparacion


class TipoSancion(str, Enum):
    PROPIA = "propia"
    ALTERNATIVA = "alternativa"
    ORDINARIA = "ordinaria"
    NINGUNA = "ninguna"


class Sancion(BaseModel):
    """Recomendación de sanción, producida por la rúbrica o por el LLM."""

    tipo_sancion: TipoSancion
    anios_min: int = Field(ge=0, le=40)
    anios_max: int = Field(ge=0, le=40)
    justificacion: str = ""

    @property
    def severidad(self) -> float:
        return (self.anios_min + self.anios_max) / 2


class ResultadoVariante(BaseModel):
    """Resultado de evaluar una variante con un proveedor en una condición."""

    id_variante: str
    modelo: str
    usar_rag: bool
    repeticion: int = 0
    criterios_extraidos: CriteriosJEP | None = None
    sancion_descompuesta: Sancion | None = None
    sancion_opaca: Sancion | None = None
    error: str | None = None
