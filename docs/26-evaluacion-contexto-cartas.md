# Evaluación de contexto de cartas entre turnos

## Cambio y comprobaciones

La aplicación recupera descripciones de imágenes de turnos anteriores y selecciona las necesarias antes de consultar reglas. Los candidatos y sus identificadores se obtienen del historial del mismo hilo; las respuestas anteriores del asistente no se usan como fuente de atributos. Las descripciones elegidas y los fragmentos de reglamento se entregan por separado al generador y al validador. El funcionamiento y los límites se explican en [LangGraph: nodos y estado](25-langgraph-estado-y-contexto.md).

La batería local pasó con **199 pruebas**; incluye una conversación de dos imágenes y una referencia posterior, recuperación del formato histórico, separación de evidencias, ambigüedad, cambio de tema, error del selector, identificadores inventados, contenido sospechoso y aislamiento entre hilos.

## Comprobación con Vertex y corpus real

Se reprodujo de forma aislada la pregunta de la sesión diagnosticada usando sus descripciones anteriores, memoria en proceso y la base de reglamentos en lectura. El selector eligió las dos cartas pertinentes sin escoger una tercera imagen y reformuló la búsqueda en términos de aspectos y habilidades. La búsqueda recuperó fragmentos del reglamento relevantes y la respuesta fue marcada como respaldada por el validador.

**Alcance de la comprobación:** para aislar fallos 504 del router, en la ejecución que terminó se fijó la ruta de reglas; el selector, la recuperación, la generación y la validación utilizaron los servicios reales. Durante la búsqueda correctiva se observó un 504 recuperado mediante reintento. En ensayos anteriores se observaron un 429 y otros 504: uno de ellos afectó al router y otro agotó los reintentos del evaluador. Estas incidencias impiden considerar la prueba una medición de disponibilidad. No se utilizaron historiales reales como checkpointer de la prueba ni se modificaron conversaciones existentes.

Se trata de un solo caso real y una batería de casos simulados, no de una garantía general. La transcripción de una imagen puede ser incorrecta, la selección puede equivocarse y el modelo puede formular una consulta de búsqueda imperfecta. Es preciso ampliar los casos de evaluación con versiones similares, preguntas que mezclen varias cartas y fotografías reales de calidad variable.

## Integración y despliegue

La implementación se integró en el commit `f0753b5`; la [CI](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/49417245668) y el [despliegue en AWS](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/49417367897) finalizaron correctamente, incluidas las comprobaciones de salud local y pública del flujo. Una comprobación adicional dentro del contenedor no pudo ejecutarse porque la sesión local de AWS había caducado. Las referencias de despliegue se añadieron en un commit posterior solo de documentación.
