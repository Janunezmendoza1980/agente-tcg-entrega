# Plan previo: Gemini 4 Hydrogen frente al modelo actual

## Objetivo y diseño

Evaluar fuera de producción `gemini-4-hydrogen` frente a `gemini-3.8-flash` en las tareas del agente. Se utilizará una copia aislada de la aplicación, credenciales Vertex propias y lectura del corpus; no se usarán historiales de producción como checkpointer. Los mensajes de la sesión de ejemplo se reproducen solo en memoria para el caso de continuidad entre cartas. Las imágenes oficiales y sus transcripciones extensas no se publicarán.

Se compararán, en secuencia y alternando el orden, los cinco casos de router, ocho del validador, tres imágenes y cuatro audios de la evaluación anterior, con dos repeticiones por modelo; tres casos de recorrido completo y un caso adicional de seguimiento entre imágenes, con una repetición por modelo. Se registran duración de extremo a extremo, errores, códigos transitorios, uso de tokens disponible, orden y resultados para revisión manual. Los audios son sintéticos; las muestras son pequeñas y reutilizadas.

## Configuración y criterio previo

El modelo actual mantiene la configuración desplegada, incluido `thinking_budget=0` donde se usa. Hydrogen no admite ese parámetro, por lo que la copia de evaluación utiliza `thinking_level=MEDIUM` y aumenta el límite de salida para dejar espacio al razonamiento; la transcripción de audio también usa `MEDIUM`. TTS, embeddings, consultas, corpus y reintentos permanecen iguales. La comparación es entre configuraciones operables, no una comparación con parámetros idénticos.

Se propondrá cambiar el modelo general solo si el candidato mejora al menos un 15 % la mediana de los recorridos completos válidos, no añade errores técnicos definitivos ni falsas aceptaciones del validador y no empeora los datos críticos de imágenes, audio, continuidad y respuestas respecto a la referencia. Las salidas se revisan manualmente y los resultados dudosos cuentan como no demostrados. Si faltan casos por errores del proveedor, no se puede asumir que la condición se cumple. No se propone modificar producción hasta completar el análisis; se documentará cualquier incidencia 429 o 504 y el resultado del despliegue si finalmente se realiza.
