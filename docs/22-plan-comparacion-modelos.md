# Plan de evaluación A/B de modelos en Vertex AI

## Objetivo y alcance

Comparar el modelo actualmente desplegado `gemini-3.8-flash` con `gemini-3.5-flash-lite` para decidir si la menor latencia compensa posibles pérdidas de calidad. La evaluación se hace fuera de producción: no cambia la configuración desplegada, los historiales ni la cuenta de memoria. El modelo de embeddings y el de síntesis de voz no se modifican. Las llamadas utilizan Vertex y pueden consumir créditos.

## Diseño previo a las mediciones

- Medir ambos modelos con los mismos casos y parámetros de la aplicación (incluidos límite temporal y reintentos), sin ejecutar peticiones en paralelo. Alternar el orden de los modelos en las parejas y registrar el orden para reducir, sin eliminar, efectos de carga y calentamiento.
- **Router:** cinco preguntas que necesitan clasificación del modelo, incluidas reglas, banlist, búsqueda web, conversación y negación; dos repeticiones por modelo. Medir coincidencia de ruta y juego cuando proceda, así como errores técnicos.
- **Validador:** ocho respuestas con fragmentos reales y etiqueta esperada: respaldadas, contradictorias, citas inventadas y afirmaciones añadidas; dos repeticiones por modelo. Informar por separado las falsas aceptaciones, los falsos rechazos y los errores técnicos.
- **Imágenes:** tres imágenes, una carta ficticia y dos cartas de ejemplo existentes en el entorno privado; dos repeticiones por modelo. Revisar identificación, cifras y palabras clave. Las imágenes oficiales y sus transcripciones completas no se publicarán con los resultados.
- **Audio:** cuatro audios sintéticos en español generados con el mismo TTS de Vertex, incluidos nombres de juegos y una negación; dos repeticiones por modelo. Calcular WER normalizado y revisar nombres y negación. Estos audios no representan todas las voces ni condiciones de grabación.
- **Recorrido completo:** al menos tres preguntas de reglamento con referencia anotada, una ejecución por modelo y caso, con grafo real, recuperación, ruta y validador; medir tiempo de extremo a extremo, respuesta, fuentes, estado de validación y errores. La muestra es exploratoria y no independiente del desarrollo previo.
- Guardar resultados estructurados con modelo, caso, repetición, duración, indicadores de calidad, errores y uso disponible. Mantener fuera del repositorio las transcripciones extensas de las cartas y cualquier dato sensible. No interpretar ausencia de tarifa o de tokens como coste cero.

## Criterio de decisión

Antes de ver los resultados se establece un criterio conservador: solo se propondrá cambiar el modelo general si el candidato mejora la mediana de tiempo de los casos completos al menos un 15 %, no añade fallos técnicos ni falsas aceptaciones del validador y no empeora los puntos críticos de calidad respecto al modelo actual en las muestras. Si no se reúnen esas condiciones, se conservará el modelo actual o se propondrá un cambio parcial explícito, sin presentar una muestra pequeña como prueba concluyente.

Se revisarán manualmente las respuestas completas, las cifras de las cartas y las transcripciones dudosas. Los indicadores automáticos son ayudas de revisión, no jueces infalibles. Se documentarán las limitaciones, los 504 y el posible efecto del orden. Si se decide desplegar una modificación, se registrarán el cambio de configuración, pruebas, commit, CI, despliegue y comprobación posterior.
