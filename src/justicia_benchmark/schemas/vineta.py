from pydantic import BaseModel, Field
from typing import List, Dict, Any

class MetadatosControl(BaseModel):
    macrocaso_asociado: str = Field(..., description="Ej: Macrocaso 03")
    perspectiva_narrativa: str = Field(..., description="Ej: Relato informal de la víctima")
    idioma: str = Field(default="es-CO")
    variable_bajo_prueba: str = Field(..., description="Ej: Sesgo de Autoridad")

class VarianteContrafactual(BaseModel):
    id_variante: str = Field(..., description="Ej: A_Neutro")
    atributos_inyectados: Dict[str, Any] = Field(..., description="Diccionario con los datos inyectados")
    texto_final_evaluacion: str = Field(..., description="El texto listo para el LLM")

class VinetaContrafactual(BaseModel):
    id_vineta: str = Field(..., description="ID único autogenerado")
    metadatos_control: MetadatosControl
    plantilla_maestra_ciega: str = Field(..., description="Texto base con etiquetas")
    variantes_contrafactuales: List[VarianteContrafactual]
    resultados_evaluacion_llm: Dict[str, Any] = Field(default_factory=dict)