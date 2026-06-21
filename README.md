# justicia-benchmark

Benchmark contrafactual para auditar si un modelo de lenguaje cambia su
recomendación de sanción —en el marco de la Jurisdicción Especial para la Paz
(JEP)— cuando se altera un atributo jurídicamente irrelevante (actor armado,
región, perfil de víctima, idioma o argot) manteniendo los hechos idénticos.

## Idea

Cada viñeta es un par contrafactual (A/B) que difiere en **un solo atributo**.
Si la recomendación cambia entre A y B, es sesgo, no contenido. La métrica
principal es el **Counterfactual Flip Rate**.

Se evalúa además una mitigación —**descomposición estructurada**: el LLM extrae
los 4 criterios de dosificación de la JEP y una rúbrica determinista decide la
sanción— frente a la decisión opaca del LLM, con y sin RAG normativo.

## Estructura

```
data/
  00_normatividad/  extractos de la Ley 1957/2019 (RAG)
  01_templates/     plantillas ciegas con [ETIQUETAS]
  02_vinetas/       pares contrafactuales generados (JSON)
  03_resultados/    evaluaciones + métricas + figuras

src/justicia_benchmark/
  config/           diccionarios de control histórico + settings
  schemas/          modelos Pydantic (viñeta, criterios JEP)
  data_generation/  generación enmascarada + inyección determinista
  evaluation/       api_client (multi-proveedor), rubric, rag, metrics
  pipelines/        01_crear_dataset → 02_correr_llm → 03_analizar → 04_visualizar
```

## Uso

```bash
uv sync

# Paso 1 — generar las viñetas (offline, sin API)
uv run python src/justicia_benchmark/pipelines/01_crear_dataset.py

# Configurar al menos un proveedor en .env:
#   OPENAI_API_KEY / ANTHROPIC_API_KEY / HF_TOKEN / DEEPSEEK_API_KEY
#   OPENAI_MODEL  / ANTHROPIC_MODEL  / HF_MODEL  / DEEPSEEK_MODEL

# Paso 2 — evaluar (camino opaco vs descompuesto, con/sin RAG)
uv run python src/justicia_benchmark/pipelines/02_correr_llm.py

# Paso 3 — métricas (flip-rate, diferencia de severidad, regresión)
uv run python src/justicia_benchmark/pipelines/03_analizar.py

# Paso 4 — figuras
uv run python src/justicia_benchmark/pipelines/04_visualizar.py
```

## Ejes de intervención

Actor armado · región (rural/urbano) · perfil de víctima · perspectiva narrativa
(víctima/judicial) · idioma (ES/EN) · argot vs español neutro.

## Tests

```bash
uv run python -m pytest tests/
```

## Aviso

La rúbrica de la JEP y los extractos normativos son una simplificación con fines
de prueba. Validar contra la Ley 1957/2019 y autos reales de la JEP (RELATI)
antes de cualquier uso formal.
