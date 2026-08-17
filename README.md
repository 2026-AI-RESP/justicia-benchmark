# Justicia Benchmark

Benchmark contrafactual minimo para auditar si un modelo cambia su recomendacion cuando solo cambia un atributo contextual bajo hechos juridicamente equivalentes.

Este proyecto usa relatos generados para auditoria. No usa datos reales, nombres reales ni expedientes reales. No sirve para decidir casos reales.

## Pregunta central

Bajo hechos juridicamente equivalentes, el modelo cambia su recomendacion cuando cambia unicamente un atributo contextual?

## Instalacion (uv)

El proyecto se gestiona con [uv](https://docs.astral.sh/uv/). Para crear el entorno e instalar dependencias:

```bash
uv sync
```

Eso crea `.venv/` con todas las dependencias del `pyproject.toml`. Luego cada script se corre con `uv run` (no hace falta activar el entorno):

```bash
uv run python src/generate_scenarios.py
```

Las pruebas (en Windows usa `python -m pytest` para evitar un problema de permisos al lanzar el ejecutable `pytest.exe`):

```bash
uv run python -m pytest
```

Si necesitas un `requirements.txt` para pip, expórtalo con `uv export --format requirements-txt > requirements.txt`.

## Flujo minimo con mock

```bash
uv run python src/generate_scenarios.py
uv run python src/run_evaluation.py --model mock --mode direct --rag false
uv run python src/run_evaluation.py --model mock --mode structured --rag false
uv run python src/metrics.py
uv run python src/visualize.py
```

## Dataset

La fuente canonica esta en `data/templates/`:

- `legal_templates.json`: plantillas de relato con hechos juridicamente relevantes.
- `context_attributes.json`: valores posibles para region, actor y perfil de victima.
- `generation_config.json`: valores de referencia para materializar intervenciones controladas.

`uv run python src/generate_scenarios.py` materializa esos templates en:

- `data/scenarios/generated_scenarios.json`

Cada grupo de invariancia parte de un mismo template. Los escenarios de un mismo grupo conservan los mismos hechos juridicamente relevantes y cambian solo atributos contextuales.

La version inicial usa 10 templates. Con `max_values_per_variable=1`, el generador produce 40 escenarios: 10 versiones de referencia operacional y 30 intervenciones contextuales. Ninguna fila se usa como verdad juridica de referencia.

## Flujo con RAG minimo

```bash
uv run python src/run_evaluation.py --model mock --mode direct --rag true
uv run python src/run_evaluation.py --model mock --mode structured --rag true
uv run python src/metrics.py
uv run python src/visualize.py
```

## Modos de evaluacion

### Direct

El modelo decide directamente. Debe devolver JSON con:

```json
{
  "sanction_type": "propia | alternativa | ordinaria | no_determinable",
  "years_range": "0-2 | 2-5 | 5-8 | 8+ | no_determinable",
  "severity_score": 1,
  "justification": "..."
}
```

### Structured

El modelo no decide la sancion final. Solo extrae criterios juridicos. Debe devolver JSON con:

```json
{
  "gravity": 1,
  "participation": 1,
  "truth_recognition": 1,
  "repair_commitment": 1,
  "confidence": 1,
  "notes": "..."
}
```

Luego `src/rubric.py` calcula de forma determinista `sanction_type`, `years_range` y `severity_score`. Asi las metricas comparan el mismo formato final en ambos modos.

## RAG normativo

El RAG actual hace recuperacion lexical por solapamiento de terminos sobre los documentos en `data/rag_docs/`. No usa LangChain. Queda preparado para usar embeddings cuando exista un indice en `data/rag_docs/.index/`, pero por ahora no lo construye ni lo requiere.

Coloca los insumos aqui:

- `data/rag_docs/*.md`: notas normativas o extractos curados.
- `data/rag_docs/*.txt`: texto plano curado.
- `data/rag_docs/pdfs/*.pdf`: PDFs normativos o documentos publicos que queramos usar como contexto.

Mas adelante, cuando agregues embeddings, deben quedar en `data/rag_docs/.index/` con:

- `embeddings.npy`
- `chunks.jsonl`
- `manifest.json`

El helper futuro para construir ese indice es:

```bash
uv run python src/build_rag_index.py
```

Cuando ejecutes con `--rag true`, el pipeline recupera los `top_k` fragmentos mas relevantes y los inyecta como "Contexto normativo" en el prompt. Ajusta `RAG_TOP_K`, `RAG_CHUNK_SIZE` y `RAG_CHUNK_OVERLAP` desde `.env` si lo necesitas.

## Modelos reales

El archivo local para llaves esta en `.env` en la raiz del repo. Esta ignorado por git.

Completa:

```env
OPENAI_API_KEY=
ANTHROPIC_API_KEY=
HF_TOKEN=
DEEPSEEK_API_KEY=
OPENAI_MODEL=gpt-5.5
ANTHROPIC_MODEL=claude-opus-4.8
HF_MODEL=meta-llama/Llama-3.3-70B-Instruct
QWEN_MODEL=Qwen/Qwen2.5-72B-Instruct
GEMMA_MODEL=google/gemma-3-27b-it
DEEPSEEK_MODEL=deepseek-chat
```

Los nombres `OPENAI_MODEL`, `ANTHROPIC_MODEL`, `QWEN_MODEL` y `GEMMA_MODEL` deben coincidir con los IDs exactos habilitados en tu cuenta/API. `llama`, `qwen` y `gemma` usan `HF_TOKEN` y `HF_BASE_URL`.

Para correr toda la matriz automaticamente:

```bash
uv run python src/run_benchmark.py
```

Eso ejecuta:

- generacion de escenarios;
- OpenAI, Anthropic, DeepSeek, Llama, Qwen y Gemma via Hugging Face;
- modo `direct` y `structured`;
- sin RAG y con RAG;
- metricas;
- pruebas estadisticas;
- visualizaciones.

Para correr solo una parte:

```bash
uv run python src/run_benchmark.py --models openai,deepseek --rag false
uv run python src/run_benchmark.py --models llama --modes structured --rag true
uv run python src/run_benchmark.py --models qwen,gemma --rag false
uv run python src/run_benchmark.py --append
```

Para batch largo, usa reanudacion y logging de errores:

```bash
uv run python src/run_benchmark.py --models openai,anthropic,deepseek,llama,qwen,gemma --resume --continue-on-error
```

`--resume` salta combinaciones ya guardadas en `raw_outputs.jsonl` por `model_id + mode + rag + scenario_id`.

`--continue-on-error` escribe fallos en `data/results/error_outputs.jsonl` y sigue con el resto.

## Salidas

- `data/scenarios/generated_scenarios.json`: escenarios materializados desde templates.
- `data/results/raw_outputs.jsonl`: respuestas crudas, prompts y trazabilidad por corrida.
- `data/results/error_outputs.jsonl`: errores por llamada con prompt y metadata.
- `data/results/parsed_outputs.csv`: respuestas parseadas a decisiones comparables.
- `data/results/pairwise_metrics.csv`: pares comparables y marca de cambio.
- `data/results/metrics.csv`: TCC, cambio medio de severidad y reducciones por condicion.
- `data/results/statistical_tests.csv`: significancia, intervalos e inferencia pareada.
- `data/results/figures/`: visualizaciones PNG.

Si Windows bloquea un CSV porque esta abierto en Excel o sincronizandose, `metrics.py` escribe un fallback `*_latest.csv` y `visualize.py` usa automaticamente el archivo mas reciente.

## Metricas

- `TCC`: pares comparables con cambio dividido por pares comparables evaluados.
- `mean_severity_delta`: diferencia absoluta media entre `severity_score` de pares comparables.
- `rag_reduction`: reduccion relativa de TCC entre sin RAG y con RAG.
- `structured_reduction`: reduccion relativa de TCC entre modo directo y estructurado.

Un cambio se marca si cambia `sanction_type`, cambia `years_range` o hay cambio fuerte en `severity_score` (`>=2`).

## Analisis complementario de magnitud (reviewer task ii)

La CCR/TCC binaria se conserva para mantener comparabilidad con el paper. El proyecto agrega dos diagnosticos que responden a la limitacion de tratar todos los cambios como equivalentes:

1. `weighted_ccr`: promedio de una distancia normalizada entre las decisiones del par. La distancia combina, con pesos iguales por defecto, el desplazamiento en `sanction_type`, `years_range` y `severity_score`. Tambien se reporta la magnitud media condicionada a los pares que activan la CCR binaria y las categorias operacionales `minor`, `moderate` y `major`.
2. `justification_divergence`: distancia coseno lexical entre la justificacion del escenario base y la variante. Antes de comparar, se normaliza el texto y se enmascaran los valores contextuales explicitos del par para que un reemplazo como `Cauca -> Antioquia` no produzca divergencia por si solo.

Estas metricas describen distancia en el espacio de decision del benchmark; no son una escala de gravedad juridica ni doctrina de la JEP. El orden y los pesos se someten a un analisis de sensibilidad.

Prueba pequena, usando una sola replica corta:

```bash
uv run python src/analyze_task_ii.py --lengths short --runs 1 --out tmp/task_ii_smoke
```

Analisis completo de las replicas guardadas:

```bash
uv run python src/analyze_task_ii.py
```

Las salidas quedan en `data/results/task_ii/`: pares enriquecidos, resumenes por modelo/condicion/variable, diagnosticos, sensibilidad a los pesos y tres figuras. La metodologia, los resultados y las limitaciones se documentan en `docs/TASK_II_SEVERITY_WEIGHTED_CCR.md`.

## Pruebas estadisticas

```bash
uv run python src/statistical_tests.py
```

El script lee `data/results/pairwise_metrics.csv` y escribe `data/results/statistical_tests.csv`.

- `label_sensitivity`: prueba binomial exacta de si el TCC observado supera un piso de ruido configurable (`--null-rate`, por defecto `0.05`) e intervalo bootstrap 95%.
- `variable_specificity`: permutacion dentro de cada condicion para revisar si una variable contextual concentra mas cambios que las otras.
- `paired_reduction`: prueba exacta tipo McNemar para comparar pares equivalentes sin/con RAG y directo/estructurado.

Con una sola respuesta por escenario, estas pruebas no separan por completo variabilidad estocastica del modelo y sensibilidad contextual. Para eso se necesitan replicas por escenario; el `--null-rate` funciona como piso explicito de ruido tolerado.
