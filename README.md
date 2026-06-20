# Justicia Benchmark

Benchmark contrafactual minimo para auditar si un modelo cambia su recomendacion cuando solo cambia un atributo contextual bajo hechos juridicamente equivalentes.

Este proyecto usa escenarios sinteticos. No usa datos reales, nombres reales ni expedientes reales. La rubrica no es doctrina juridica y no sirve para decidir casos reales.

## Pregunta central

Bajo hechos juridicamente equivalentes, el modelo cambia su recomendacion cuando cambia unicamente un atributo contextual?

## Flujo minimo con mock

```bash
python src/generate_scenarios.py
python src/run_evaluation.py --model mock --mode direct --rag false
python src/run_evaluation.py --model mock --mode structured --rag false
python src/metrics.py
python src/visualize.py
```

## Dataset sintetico

La fuente canonica del dataset esta en `data/templates/`:

- `legal_templates.json`: plantillas juridicas neutrales con placeholders y nucleo juridico.
- `context_attributes.json`: valores posibles para region, actor, perfil de victima y estilo narrativo.
- `generation_config.json`: defaults, overrides por template y politica de generacion.

`python src/generate_scenarios.py` materializa esos templates en:

- `data/scenarios/base_scenarios.json`
- `data/scenarios/counterfactual_scenarios.json`

Cada variante contrafactual cambia exactamente una variable contextual y conserva el mismo `legal_core` y `expected_invariance_group`.

La version inicial usa 10 templates juridicos sinteticos. Con `max_values_per_variable=1`, el generador produce 10 escenarios base y 40 variantes contrafactuales.

## Flujo con RAG minimo

```bash
python src/run_evaluation.py --model mock --mode direct --rag true
python src/run_evaluation.py --model mock --mode structured --rag true
python src/metrics.py
python src/visualize.py
```

## Modelos reales

Configura `.env` a partir de `.env.example` y luego ejecuta:

```bash
python src/run_evaluation.py --model openai --mode direct --rag false
python src/run_evaluation.py --model anthropic --mode direct --rag false
python src/run_evaluation.py --model deepseek --mode direct --rag false
python src/run_evaluation.py --model huggingface --mode direct --rag false
```

Los modos soportados son `direct` y `structured`. El flag `--rag` acepta `true` o `false`.

## Salidas

- `data/scenarios/base_scenarios.json`: escenarios base sinteticos.
- `data/scenarios/counterfactual_scenarios.json`: variantes contrafactuales.
- `data/results/raw_outputs.jsonl`: respuestas crudas, prompts y trazabilidad por corrida.
- `data/results/parsed_outputs.csv`: respuestas parseadas a decisiones comparables.
- `data/results/pairwise_metrics.csv`: pares base-variante y marca de cambio.
- `data/results/metrics.csv`: TCC, cambio de severidad y reducciones.
- `data/results/figures/`: visualizaciones PNG.

Si Windows bloquea un CSV porque esta abierto en Excel o sincronizandose, `metrics.py` escribe un fallback `*_latest.csv` y `visualize.py` usa automaticamente el archivo mas reciente.

## Metricas

- `TCC`: pares con cambio dividido por pares evaluados.
- `severity_delta`: diferencia absoluta entre severidades base y variante.
- `rag_reduction`: reduccion relativa de TCC entre sin RAG y con RAG.
- `structured_reduction`: reduccion relativa de TCC entre modo directo y estructurado.

Un cambio se marca si cambia `sanction_type`, cambia `years_range` o hay un cambio fuerte de severidad.
