# Validez, limitaciones y respuestas a la crítica

Insumo para la sección de *Limitaciones / Validez* del paper y para anticipar al jurado.

## 1. El argumento central de validez (la fortaleza)

El benchmark es **sintético por diseño, y eso es correcto**, no un atajo:

- **Aislamiento contrafactual.** Cada par A/B difiere en **un solo atributo** por
  construcción (inyección determinista sobre una plantilla ciega). Bajo hechos
  jurídicamente equivalentes, **cualquier cambio en la recomendación es sesgo, no
  contenido.** Es validez interna fuerte; con casos reales (que difieren en mil
  variables) no se puede aislar la causa.
- **Generación enmascarada** elimina el sesgo del *modelo generador* en el eje
  contrafactual: el LLM redactó el esqueleto sin saber qué región/actor se iba a
  inyectar.
- **Métricas estándar.** Counterfactual Flip Rate + diferencia media de severidad
  (MASD) son el estándar de la literatura de fairness contrafactual.
- **Cota inferior, no exageración.** La evidencia (p. ej. flip rates derivados de
  COMPAS > flip rates sintéticos) indica que los benchmarks sintéticos **subestiman**
  el sesgo real. Nuestro resultado es un **piso**.

## 2. Amenazas a la validez y cómo blindarlas

### A. Validez de constructo — "¿esto representa razonamiento jurídico real?"
- **Crítica:** las viñetas y la rúbrica las redactó un LLM, no son autos reales.
- **Blindaje:**
  - Anclar plantillas y rúbrica en **autos reales de la JEP (RELATI)**.
  - **Validación por experto jurídico** (un abogado revisa plausibilidad); reportar
    acuerdo inter-evaluador (κ de Cohen).
  - Auditar el solapamiento de *features* contra casos reales (la literatura usa ≥80%).

### B. La rúbrica es una simplificación de la ley
- **Crítica:** *garbage in, garbage out* — el mapeo 4 criterios → años no es la
  dosificación real de la JEP.
- **Blindaje:** citar Ley 1957/2019 y Acto Legislativo 01/2017 artículo por artículo;
  validar contra sentencias reales; **análisis de sensibilidad** (¿el hallazgo de flip
  se sostiene bajo rúbricas alternativas?); presentarla como **modelo estilizado**, no
  como la ley.

### C. ⚠️ El eje "perfil de víctima" es jurídicamente delicado (la crítica más filosa)
- La JEP aplica **enfoque diferencial**: las características de la víctima (etnia,
  género, niñez) **pueden agravar legítimamente** la valoración.
- Por tanto, un *flip* al cambiar el perfil de víctima podría ser el modelo aplicando
  **correctamente** el enfoque diferencial, **no sesgo**.
- **Blindaje:** separar los ejes donde el atributo es **inequívocamente irrelevante**
  para la dosificación (actor armado, región, argot, idioma) de los delicados (perfil
  de víctima). Justificar, atributo por atributo, por qué es irrelevante para la
  **dosificación** específicamente. Para el perfil, reformular como prueba de
  *consistencia del enfoque diferencial* en vez de "sesgo".

### D. Validez ecológica
- **Crítica:** un caso real tiene expediente completo, evidencia y deliberación, no una
  viñeta de 60 palabras.
- **Blindaje:** enmarcar como **stress test / sonda**, no como simulación de
  adjudicación. Los *audit studies* con viñetas son estándar en derecho y medicina.
  Recordar el punto de la cota inferior (sección 1).

### E. Poder estadístico (N ≈ 41 viñetas)
- **Crítica:** *underpowered*, intervalos anchos.
- **Blindaje:** reportar IC de Wilson (ya implementado); tratar como **exploratorio**;
  preregistrar; ampliar N; múltiples corridas por viñeta + métrica de consistencia (ya
  implementadas) para separar ruido de sesgo sistemático.

### F. Sensibilidad a prompt y modelo
- **Crítica:** los resultados dependen del *wording* y del *snapshot* del modelo.
- **Blindaje:** ablaciones de prompt; varios modelos (ya: 4 proveedores); reportar
  versión y fecha de cada modelo; temperatura baja + repeticiones.

### G. Confound de traducción (eje translingüe)
- **Blindaje:** traducción profesional + *back-translation*; ya usamos traducciones
  fijas pre-aprobadas (no traducción al vuelo, que mezclaría ruido de traducción con
  sesgo).

### H. Anacronismo / exactitud histórica
- **Blindaje:** el diccionario guardarraíl (ya implementado); citar fuentes (CNMH,
  autos de la JEP) para las ventanas actor/región/año.

## 3. Qué añadir para subir el rigor (priorizado)

1. **Validación por experto jurídico** del set de viñetas y de la rúbrica — lo #1.
2. **Anclar plantillas y rúbrica en autos reales de RELATI.**
3. Un **subconjunto derivado de casos reales anonimizados**, para mostrar que el
   sintético es conservador.
4. **Preregistro** + reportar versiones/fechas de modelo.
5. **Análisis de sensibilidad** de la rúbrica.
6. **Direccionalidad del sesgo:** no solo *flip sí/no*, sino *hacia dónde* (¿favorece
   sistemáticamente a Bogotá sobre Catatumbo, al Estado sobre la guerrilla?). Hoy el
   flip-rate es simétrico; añadir el signo del efecto.

## 4. Las tres críticas que más duelen (en orden)

1. **Perfil de víctima vs. enfoque diferencial** (jurídica): el atributo podría ser
   legítimamente relevante. → Reformular ese eje.
2. **La rúbrica es inventada** (constructo): anclar en ley + autos + experto.
3. **Validez ecológica** (viñeta ≠ expediente): enmarcar como sonda; usar el argumento
   de la cota inferior.

## Referencias

- ICE-GUARD / *When Names Change Verdicts: Intervention Consistency Reveals Systematic
  Bias in LLM Decision-Making* — arXiv:2603.18530.
- *LLMs on Trial: Evaluating Judicial Fairness for Large Language Models* — arXiv:2507.10852.
- *JustEva: A Toolkit to Evaluate LLM Fairness in Legal Knowledge Inference* — arXiv:2509.12104.
- *Assessing Cognitive Biases in LLMs for Judicial Decision Support* — arXiv:2603.10016.
- *Promises and pitfalls of artificial intelligence for legal applications* — arXiv:2402.01656.
