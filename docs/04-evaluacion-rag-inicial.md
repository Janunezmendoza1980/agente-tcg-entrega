# Evaluación inicial del RAG y CRAG

Nota posterior: el nodo de validación se incorporó después de esta evaluación; ver `06-validacion-respuestas.md`. La evaluación ampliada de recuperación está en `07-evaluacion-recuperacion.md`.

## Objetivo y método

El 13 de diciembre de 2026 se ejecutaron ocho preguntas con la implementación existente contra PostgreSQL/pgvector en Neon y Vertex AI: una por cada reglamento, una pregunta ajena al corpus y una pregunta sin indicar el juego. La ejecución invoca directamente `ReglasCRAG`, no el router ni la interfaz completa. Los casos y la referencia de las preguntas con respuesta comprobada están en `casos-evaluacion-rag.json`; las respuestas, fuentes y tiempos brutos están en `evidencias/evaluacion-rag-inicial.json`.

Se utilizó `gemini-embedding-001` con vectores de 768 dimensiones en `europe-west4` y `gemini-3.8-flash` en el endpoint global. Una llamada previa de embeddings al endpoint global y una de generación a la región devolvieron 404. La implementación CRAG ya utiliza clientes separados para ambas ubicaciones. Las llamadas reales usaron el proyecto de Google configurado por el usuario; no se ha calculado el coste de esta ejecución.

## Resultados observados

| Caso | Estado informado | Tiempo | Observación |
| --- | --- | ---: | --- |
| Cyberpunk: cómo ganar | suficiente | 58,30 s | Respuesta con fuentes del reglamento; revisión detallada pendiente. |
| Lorcana: lore para ganar | suficiente | 25,89 s | Indica 20 o más puntos en la regla general, coherente con la referencia seleccionada. También menciona Pack Rush, pendiente de revisar. |
| Flesh and Blood: cómo ganar | parcial | 36,44 s | Respuesta citada; revisión detallada pendiente. |
| Magic: mano inicial | suficiente | 42,73 s | Indica siete cartas normalmente, coherente con la regla 103.5 seleccionada. |
| One Piece: mazo vacío | parcial | 68,62 s | Identifica condición de derrota, coherente con la referencia seleccionada. La explicación adicional requiere revisión. La reformulación sufrió un 504 y se reintentó. |
| Star Wars: cómo ganar | suficiente | 23,89 s | Respuesta con fuentes del reglamento; revisión detallada pendiente. |
| Tiempo en Madrid, con filtro Magic | insuficiente | 22,03 s | Reconoce que los reglamentos no aportan información suficiente. |
| Tamaño de mazo, sin juego | ambiguo | 0,22 s | Devuelve tres candidatos; la interfaz del grafo debe pedir la aclaración. |

No se ha verificado cada afirmación de cada respuesta frente a todas las páginas citadas. «Suficiente» y «parcial» son etiquetas del propio sistema, no una calificación de la respuesta. Esta muestra es demasiado pequeña para calcular métricas fiables o concluir que los seis juegos funcionan en general.

## Hallazgos y trabajo pendiente

- El CRAG considera «suficiente» cuando reúne al menos cinco fragmentos que el modelo evalúa como relevantes. Ese número no mide por sí mismo la suficiencia real de la evidencia. No existe aquí un umbral de distancia calibrado con una muestra representativa.
- Los tiempos medidos por caso incluyen las llamadas al proveedor y la búsqueda, pero no desglosan cada etapa. Una ejecución tardó 68,62 s y registró un error transitorio 504. Hay que medir la latencia por etapa y revisar los reintentos antes de exponer la aplicación.
- La evaluación se ha hecho directamente sobre CRAG. Quedan por probar la ruta completa de la interfaz, el aislamiento de conversaciones y el comportamiento con credenciales y servicios reales.
- Se necesita un conjunto más amplio con respuestas y referencias revisadas, incluidos casos sin respuesta, límites y ambigüedad, para calibrar la recuperación y medir su calidad.
- Falta el nodo del reto que compruebe la respuesta generada contra los fragmentos. La evaluación actual filtra relevancia antes de generar, pero no valida después cada respuesta.
