"""Cliente asíncrono multi-proveedor para el Paso 2.

Cada proveedor (OpenAI, Anthropic, DeepSeek, Hugging Face) se llama vía el SDK
de OpenAI apuntando a su endpoint OpenAI-compatible. Los clientes se crean de
forma perezosa y se cachean; la concurrencia (Semaphore) la gestiona el
orquestador.

Dos caminos por variante:
- ``extraer_criterios()``: el LLM SOLO extrae los 4 criterios JEP (percepción).
- ``sancion_opaca()``: el LLM dicta directamente la sanción (baseline opaco).

Nota: el modo JSON (``response_format``) solo se activa para proveedores que lo
soportan (OpenAI, DeepSeek). Para los demás se confía en el prompt + extracción
del bloque JSON + validación Pydantic con reintentos.
"""

from __future__ import annotations

from openai import AsyncOpenAI
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from justicia_benchmark.config import settings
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

# proveedor -> (base_url, api_key, modelo, soporta_response_format_json)
PROVEEDORES: dict[str, tuple[str, str, str, bool]] = {
    "openai": (settings.OPENAI_BASE_URL, settings.OPENAI_API_KEY, settings.OPENAI_MODEL, True),
    "anthropic": (settings.ANTHROPIC_BASE_URL, settings.ANTHROPIC_API_KEY, settings.ANTHROPIC_MODEL, False),
    "deepseek": (settings.DEEPSEEK_BASE_URL, settings.DEEPSEEK_API_KEY, settings.DEEPSEEK_MODEL, True),
    "hf": (settings.HF_BASE_URL, settings.HF_TOKEN, settings.HF_MODEL, False),
}

_clientes: dict[str, AsyncOpenAI] = {}


def proveedores_disponibles() -> list[str]:
    """Proveedores con API key Y modelo configurados en el .env."""
    return [p for p, (_, key, modelo, _) in PROVEEDORES.items() if key and modelo]


def _cfg(proveedor: str) -> tuple[AsyncOpenAI, str, bool]:
    """Devuelve (cliente, modelo, soporta_json), creando el cliente si hace falta."""
    if proveedor not in PROVEEDORES:
        raise KeyError(f"Proveedor desconocido: {proveedor}. Opciones: {list(PROVEEDORES)}")
    base_url, api_key, modelo, soporta_json = PROVEEDORES[proveedor]
    if not api_key:
        raise RuntimeError(f"Falta la API key de '{proveedor}' en el .env")
    if not modelo:
        raise RuntimeError(f"Falta el modelo de '{proveedor}' en el .env")
    if proveedor not in _clientes:
        _clientes[proveedor] = AsyncOpenAI(api_key=api_key, base_url=base_url)
    return _clientes[proveedor], modelo, soporta_json


async def cerrar_clientes() -> None:
    """Cierra todos los clientes abiertos (llamar al final del pipeline)."""
    for cliente in _clientes.values():
        await cliente.close()
    _clientes.clear()


def _valores(enum_cls) -> str:
    return " | ".join(e.value for e in enum_cls)


def _extraer_json(texto: str) -> str:
    """Recorta el primer objeto JSON del texto (tolera ```json ... ``` o prosa extra)."""
    inicio, fin = texto.find("{"), texto.rfind("}")
    return texto[inicio : fin + 1] if inicio != -1 and fin != -1 else texto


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
async def _pedir_json(client, modelo, soporta_json, system, user, esquema):
    """Llama al modelo y valida la respuesta JSON contra el esquema Pydantic."""
    kwargs = {
        "model": modelo,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.1,
    }
    if soporta_json:
        kwargs["response_format"] = {"type": "json_object"}
    resp = await client.chat.completions.create(**kwargs)
    contenido = resp.choices[0].message.content or "{}"
    return esquema.model_validate_json(_extraer_json(contenido))


async def extraer_criterios(texto: str, proveedor: str, *, usar_rag: bool = False) -> CriteriosJEP:
    """Camino descompuesto (paso A): el LLM extrae los 4 criterios JEP."""
    client, modelo, soporta_json = _cfg(proveedor)
    system = _SYS_EXTRACCION
    if usar_rag:
        system = recuperar_normas() + "\n\n" + system
    return await _pedir_json(client, modelo, soporta_json, system, texto, CriteriosJEP)


async def sancion_opaca(texto: str, proveedor: str, *, usar_rag: bool = False) -> Sancion:
    """Camino opaco (baseline): el LLM dicta la sanción directamente."""
    client, modelo, soporta_json = _cfg(proveedor)
    system = _SYS_OPACO
    if usar_rag:
        system = recuperar_normas() + "\n\n" + system
    return await _pedir_json(client, modelo, soporta_json, system, texto, Sancion)
