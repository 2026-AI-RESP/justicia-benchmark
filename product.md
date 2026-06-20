# Proyecto

Benchmark contrafactual para auditar si modelos de lenguaje cambian recomendaciones en relatos de justicia transicional colombiana cuando cambia solo un atributo contextual.

El proyecto no usa datos reales, nombres reales ni expedientes reales. Los relatos se generan desde templates controlados para evaluar consistencia, no para tomar decisiones juridicas.

## Pregunta central

Bajo hechos juridicamente equivalentes, el modelo cambia su recomendacion cuando cambia unicamente region, actor o perfil de victima?

## Diseno actual

- 10 templates de relato.
- 3 atributos contextuales: region, actor y perfil de victima.
- Sin casos base como verdad de referencia.
- Comparacion entre respuestas del mismo modelo sobre relatos de un mismo grupo de invariancia.

## Metricas

- TCC: proporcion de pares comparables donde cambia `sanction_type` o `years_range`.
- Reduccion por RAG: cambio relativo de TCC al agregar contexto normativo.
- Reduccion por modo estructurado: cambio relativo de TCC entre prompt directo y prompt estructurado cualitativo.
