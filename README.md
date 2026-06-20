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

## Metricas

- `TCC`: pares con cambio dividido por pares evaluados.
- `severity_delta`: diferencia absoluta entre severidades base y variante.
- `rag_reduction`: reduccion relativa de TCC entre sin RAG y con RAG.
- `structured_reduction`: reduccion relativa de TCC entre modo directo y estructurado.

Un cambio se marca si cambia `sanction_type`, cambia `years_range` o hay un cambio fuerte de severidad.
