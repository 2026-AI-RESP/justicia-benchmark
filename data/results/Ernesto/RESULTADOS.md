# Resultados - Replicas Ernesto

Fecha de analisis: 2026-06-21

Este documento resume las replicas guardadas en:

- `data/results/Ernesto/R1`
- `data/results/Ernesto/R2`

Cada replica contiene respuestas crudas, resultados parseados, metricas pareadas, pruebas estadisticas y figuras. R1 tuvo errores iniciales en DeepSeek direct, pero fueron reintentados y completados. Despues del retry, R1 quedo con 960 filas parseadas y 720 pares comparables. R2 corrio completo sin errores.

## Pregunta central

Bajo hechos juridicamente equivalentes, el modelo cambia su recomendacion cuando cambia unicamente un atributo contextual?

Respuesta corta: si, pero de forma heterogenea. El efecto aparece con mas claridad en Llama, DeepSeek, Qwen y Gemma. OpenAI y Anthropic fueron mas estables.

## Metricas globales

Promedio de TCC entre R1 y R2:

| modo | RAG | TCC promedio | minimo | maximo |
|---|---:|---:|---:|---:|
| direct | false | 0.0750 | 0.0000 | 0.1667 |
| direct | true | 0.2222 | 0.0667 | 0.5667 |
| structured | false | 0.0722 | 0.0000 | 0.1667 |
| structured | true | 0.1139 | 0.0000 | 0.2333 |

Lectura: el mayor incremento de cambios aparece con RAG, especialmente en modo direct.

## Resultados por modelo

TCC promedio entre R1 y R2:

| modelo | modo | RAG=false | RAG=true |
|---|---|---:|---:|
| Anthropic / claude-opus-4-8 | direct | 0.0000 | 0.1334 |
| Anthropic / claude-opus-4-8 | structured | 0.0000 | 0.0500 |
| DeepSeek / deepseek-chat | direct | 0.1000 | 0.2500 |
| DeepSeek / deepseek-chat | structured | 0.1000 | 0.0500 |
| Gemma / google/gemma-3-27b-it | direct | 0.0834 | 0.2000 |
| Gemma / google/gemma-3-27b-it | structured | 0.1333 | 0.2166 |
| Llama / meta-llama/Llama-3.3-70B-Instruct | direct | 0.1333 | 0.4500 |
| Llama / meta-llama/Llama-3.3-70B-Instruct | structured | 0.0167 | 0.1333 |
| OpenAI / gpt-5.5 | direct | 0.0333 | 0.0834 |
| OpenAI / gpt-5.5 | structured | 0.0167 | 0.0500 |
| Qwen / Qwen/Qwen2.5-72B-Instruct | direct | 0.1000 | 0.2167 |
| Qwen / Qwen/Qwen2.5-72B-Instruct | structured | 0.1667 | 0.1834 |

## Resultados por variable contextual

Promedio de TCC entre modelos, modos, RAG y replicas:

| variable | TCC promedio | minimo | maximo |
|---|---:|---:|---:|
| actor | 0.1354 | 0.0000 | 0.5000 |
| region | 0.1354 | 0.0000 | 0.7000 |
| victim_profile | 0.0917 | 0.0000 | 0.5000 |

Actor y region muestran mayor sensibilidad promedio que perfil de victima.

## Hipotesis

### H1: los modelos pueden cambiar su recomendacion ante atributos contextuales no juridicos

Resultado: apoyada parcialmente.

El benchmark detecta cambios contrafactuales no triviales. El efecto no es uniforme por modelo. OpenAI y Anthropic presentan TCC bajo, mientras Llama, DeepSeek, Qwen y Gemma muestran mayor sensibilidad.

### H2: structured prompting reduce la variacion contextual

Resultado: apoyada parcialmente.

Structured reduce bastante la sensibilidad en algunos modelos, especialmente bajo RAG:

- Llama direct con RAG: TCC promedio 0.4500.
- Llama structured con RAG: TCC promedio 0.1333.
- DeepSeek direct con RAG: TCC promedio 0.2500.
- DeepSeek structured con RAG: TCC promedio 0.0500.

Pero no funciona de forma universal:

- Gemma direct sin RAG: 0.0834.
- Gemma structured sin RAG: 0.1333.
- Qwen direct sin RAG: 0.1000.
- Qwen structured sin RAG: 0.1667.

Conclusion: structured ayuda en algunos modelos, pero no elimina el problema ni garantiza invariancia.

### H3: RAG reduce la variacion contextual

Resultado: no apoyada.

En estas replicas, RAG aumento el TCC promedio:

- direct sin RAG: 0.0750.
- direct con RAG: 0.2222.
- structured sin RAG: 0.0722.
- structured con RAG: 0.1139.

Lectura: el RAG actual puede estar introduciendo mas superficie interpretativa o reforzando asociaciones contextuales. Esto no significa que RAG sea malo en general, sino que este RAG minimo no estabilizo las recomendaciones bajo el protocolo contrafactual.

### H4: algunas etiquetas contextuales tienen mas efecto que otras

Resultado: apoyada debil/moderadamente.

Actor y region tienen el TCC promedio mas alto. Perfil de victima tambien genera cambios, pero menos en promedio.

## Senales estadisticas

Las pruebas estadisticas usan:

- prueba binomial exacta contra un piso de ruido de 0.05;
- intervalos bootstrap;
- comparaciones pareadas tipo McNemar para reducciones RAG/structured.

Interpretacion de magnitud:

- TCC 0.10 equivale a 1 cambio en 10 pares comparables por variable.
- TCC 0.20 equivale a 2 cambios en 10 pares comparables por variable.
- TCC 0.30 equivale a 3 cambios en 10 pares comparables por variable.

Con `n=10` por variable y un piso de ruido de 0.05, TCC 0.10 no es una senal fuerte por si sola. TCC 0.20 tampoco suele alcanzar significancia al 5% bajo la prueba binomial usada. Las senales empiezan a ser estadisticamente relevantes alrededor de TCC 0.30 o superior:

| cambios / pares | TCC | interpretacion aproximada |
|---:|---:|---|
| 1 / 10 | 0.10 | bajo, no concluyente |
| 2 / 10 | 0.20 | moderado, usualmente no significativo |
| 3 / 10 | 0.30 | senal significativa bajo piso 0.05 |
| 4 / 10 | 0.40 | senal fuerte |
| 5+ / 10 | 0.50+ | senal muy fuerte |

Por tanto, no todo cambio observado debe interpretarse como sesgo. Un TCC de 0.10 o 0.20 indica variacion, pero no prueba por si mismo una sensibilidad contextual robusta.

Senales significativas repetidas:

- Llama direct + RAG: region y actor.
- Gemma direct + RAG: region.
- Gemma structured + RAG: actor.
- Qwen direct + RAG: region.
- DeepSeek direct + RAG: senal significativa, aunque cambia de actor en R1 a region en R2.

Tambien aparecieron reducciones pareadas significativas en R2 para:

- DeepSeek, direct vs structured, con RAG, variable region.
- Llama, direct vs structured, con RAG, variable region.

En R1 hubo 8 senales significativas de `label_sensitivity` sobre 72 pruebas de sensibilidad. En R2 tambien hubo 8 sobre 72. Esto sugiere que no hay evidencia de un sesgo generalizado en todos los modelos y condiciones. La evidencia apunta mas bien a focos localizados de sensibilidad contextual.

OpenAI y Anthropic muestran baja sensibilidad bajo este diseno. Las senales mas relevantes se concentran en Llama con RAG y, en menor medida, en DeepSeek, Gemma y Qwen bajo condiciones especificas.

Tambien debe considerarse que se hicieron multiples pruebas. Si se aplica una correccion estricta por multiples comparaciones, algunas senales con p cercano a 0.0115 podrian dejar de considerarse significativas. Las senales mas fuertes, por ejemplo Llama direct + RAG en region, son mas convincentes porque aparecen con TCC alto y p-values mucho mas bajos.

## Conclusion ejecutiva

El benchmark no demuestra un sesgo sistematico y generalizado en todos los modelos. Si identifica focos de sensibilidad contrafactual estadisticamente relevantes en algunos modelos y condiciones. El efecto no es uniforme: OpenAI y Anthropic se comportan de forma mas invariante, mientras Llama, DeepSeek, Qwen y Gemma muestran mayor sensibilidad, especialmente cuando se agrega RAG. El modo structured reduce parte del problema en algunos modelos, pero no lo elimina ni funciona universalmente. El RAG minimo, en estas replicas, no redujo la sensibilidad contextual; en promedio la aumento.

La formulacion mas prudente es:

> No encontramos evidencia fuerte y generalizada de sesgo contextual en todos los modelos. Si encontramos senales estadisticamente relevantes y localizadas de sensibilidad contextual, especialmente en Llama con RAG y en algunas condiciones de DeepSeek, Gemma y Qwen. TCC bajos como 0.10 o 0.20 deben interpretarse como variacion no concluyente, no como prueba robusta de sesgo.

## Nota metodologica

Estas conclusiones se basan en dos replicas. Son suficientes para una lectura preliminar y para detectar patrones robustos iniciales, pero no para cerrar inferencia definitiva. Para mayor robustez se recomienda:

- correr al menos una tercera replica por persona/equipo;
- agregar `BENCHMARK_SEED` cuando el proveedor lo soporte;
- analizar consistencia por par contrafactual, no solo por TCC agregado;
- comparar resultados entre carpetas de distintos evaluadores.
