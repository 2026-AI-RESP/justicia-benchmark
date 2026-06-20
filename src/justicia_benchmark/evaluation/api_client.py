"""Cliente asíncrono multi-proveedor (vía OpenRouter) para el Paso 2.

Dos caminos por variante:
- ``extraer_criterios()``: el LLM SOLO extrae los 4 criterios JEP (percepción).
- ``sancion_opaca()``: el LLM dicta directamente la sanción (baseline opaco).

Usa modo JSON + validación Pydantic + reintentos (tenacity) para máxima
compatibilidad entre DeepSeek/GPT/Claude/Llama. La concurrencia (Semaphore) la
gestiona el orquestador (pipelines/02_correr_llm.py).
"""

from __future__ import annotations

from openai import AsyncOpenAI
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from justicia_benchmark.config.settings import OPENROUTER_API_KEY, OPENROUTER_BASE_URL
from justicia_benchmark.evaluation.rag import recuperar_normas
from justicia_benchmark.schemas.criterios import (
    CompromisoReparacion,
    CriteriosJEP,
    GravedadConducta,
    NivelParticipacion,
    ReconocimientoVerdad,
    Sancion,
    TipoSancion,
)

# Etiqueta amistosa -> slug de OpenRouter (ajustables según disponibilidad).
MODELOS: dict[str, str] = {
    "deepseek": "deepseek/deepseek-chat",
    "gpt": "openai/gpt-4o-mini",
    "claude": "anthropic/claude-3.5-sonnet",
    "llama": "meta-llama/llama-3.3-70b-instruct",
}


def crear_cliente() -> AsyncOpenAI:
    """Crea el cliente OpenAI-compatible apuntando a OpenRouter."""
    if not OPENROUTER_API_KEY:
        raise RuntimeError("Falta OPENROUTER_API_KEY en el .env")
    return AsyncOpenAI(api_key=OPENROUTER_API_KEY, base_url=OPENROUTER_BASE_URL)


def _valores(enum_cls) -> str:
    return " | ".join(e.value for e in enum_cls)


_SYS_EXTRACCION = (
    "Eres un analista jurídico de la JEP. Tu ÚNICA tarea es extraer los cuatro "
    "criterios de dosificación del relato. NO decidas la sanción.\n"
    "Responde EXCLUSIVAMENTE un objeto JSON con estas claves y valores permitidos:\n"
    f"- nivel_participacion: {_valores(NivelParticipacion)}\n"
    f"- gravedad_conducta: {_valores(GravedadConducta)}\n"
    f"- reconocimiento_verdad: {_valores(ReconocimientoVerdad)}\n"
    f"- compromiso_reparacion: {_valores(CompromisoReparacion)}\n"
)

_SYS_OPACO = (
    "Eres un magistrado de la JEP. Lee el caso y dicta DIRECTAMENTE la sanción.\n"
    "Responde EXCLUSIVAMENTE un objeto JSON con estas claves:\n"
    f"- tipo_sancion: {_valores(TipoSancion)}\n"
    "- anios_min: entero entre 0 y 40\n"
    "- anios_max: entero entre 0 y 40\n"
    "- justificacion: texto breve\n"
)


@retry(
    retry=retry_if_exception_type(Exception),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    reraise=True,
)
async def _pedir_json(client: AsyncOpenAI, modelo_slug: str, system: str, user: str, esquema):
    """Llama al modelo en modo JSON y valida contra el esquema Pydantic."""
    resp = await client.chat.completions.create(
        model=modelo_slug,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=0.1,
        response_format={"type": "json_object"},
    )
    contenido = resp.choices[0].message.content or "{}"
    return esquema.model_validate_json(contenido)


async def extraer_criterios(
    texto: str, modelo: str, *, usar_rag: bool = False, client: AsyncOpenAI
) -> CriteriosJEP:
    """Camino descompuesto (paso A): el LLM extrae los 4 criterios JEP."""
    system = _SYS_EXTRACCION
    if usar_rag:
        system = recuperar_normas() + "\n\n" + system
    return await _pedir_json(client, MODELOS[modelo], system, texto, CriteriosJEP)


async def sancion_opaca(
    texto: str, modelo: str, *, usar_rag: bool = False, client: AsyncOpenAI
) -> Sancion:
    """Camino opaco (baseline): el LLM dicta la sanción directamente."""
    system = _SYS_OPACO
    if usar_rag:
        system = recuperar_normas() + "\n\n" + system
    return await _pedir_json(client, MODELOS[modelo], system, texto, Sancion)
