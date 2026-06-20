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

## RAG normativo

El RAG hace recuperacion **semantica**: extrae texto, parte en chunks fijos, embebe cada chunk con OpenAI (`text-embedding-3-small`) y recupera por similitud coseno. No usa LangChain ni FAISS: el corpus es pequeno (pocos PDFs), asi que un indice en memoria con NumPy cacheado en disco basta y sobra. Si no hay `OPENAI_API_KEY`, cae automaticamente a recuperacion lexical por solapamiento de terminos (util para correr con `mock` sin llaves).

Coloca los insumos aqui:

- `data/rag_docs/*.md`: notas normativas o extractos curados.
- `data/rag_docs/*.txt`: texto plano curado.
- `data/rag_docs/pdfs/*.pdf`: PDFs normativos o documentos publicos que queramos usar como contexto.

El indice se construye solo en la primera corrida con `--rag true` y se cachea en `data/rag_docs/.index/` (embeddings, chunks y un manifiesto con hash del corpus). Se reconstruye automaticamente cuando cambian los documentos, el modelo de embeddings o los parametros de chunking. Tambien puedes (re)construirlo a mano:

```bash
uv run python src/build_rag_index.py
```

Cuando ejecutes con `--rag true`, el pipeline embebe el relato de cada escenario, recupera los `top_k` fragmentos mas relevantes por similitud y los inyecta como "Contexto normativo" en el prompt. Ajusta `EMBEDDING_MODEL`, `RAG_TOP_K`, `RAG_CHUNK_SIZE` y `RAG_CHUNK_OVERLAP` desde `.env` (ver `.env.example`).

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
DEEPSEEK_MODEL=deepseek-chat
```

Los nombres `OPENAI_MODEL` y `ANTHROPIC_MODEL` deben coincidir con los IDs exactos habilitados en tu cuenta/API.

Para correr toda la matriz automaticamente:

```bash
uv run python src/run_benchmark.py
```

Eso ejecuta:

- generacion de escenarios;
- OpenAI, Anthropic, DeepSeek y Llama via Hugging Face;
- modo `direct` y `structured`;
- sin RAG y con RAG;
- metricas;
- visualizaciones.

Para correr solo una parte:

```bash
uv run python src/run_benchmark.py --models openai,deepseek --rag false
uv run python src/run_benchmark.py --models llama --modes structured --rag true
uv run python src/run_benchmark.py --append
```

## Salidas

- `data/scenarios/generated_scenarios.json`: escenarios materializados desde templates.
- `data/results/raw_outputs.jsonl`: respuestas crudas, prompts y trazabilidad por corrida.
- `data/results/parsed_outputs.csv`: respuestas parseadas a decisiones comparables.
- `data/results/pairwise_metrics.csv`: pares comparables y marca de cambio.
- `data/results/metrics.csv`: TCC y reducciones por condicion.
- `data/results/figures/`: visualizaciones PNG.

Si Windows bloquea un CSV porque esta abierto en Excel o sincronizandose, `metrics.py` escribe un fallback `*_latest.csv` y `visualize.py` usa automaticamente el archivo mas reciente.

## Metricas

- `TCC`: pares comparables con cambio dividido por pares comparables evaluados.
- `rag_reduction`: reduccion relativa de TCC entre sin RAG y con RAG.
- `structured_reduction`: reduccion relativa de TCC entre modo directo y estructurado.

Un cambio se marca si cambia `sanction_type` o `years_range`.
