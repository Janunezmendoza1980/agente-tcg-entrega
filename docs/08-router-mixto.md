# Router mixto

## Función

El router decide a qué parte del grafo enviar un mensaje. Primero intenta resolverlo con reglas deterministas sobre el mensaje completo; si no encaja en un patrón inequívoco, utiliza el modelo con salida JSON estructurada. El estado guarda `origen_router` con `reglas`, `modelo` o `error_modelo` para facilitar la inspección y la futura integración con LangFuse.

Las reglas iniciales son deliberadamente reducidas:

- Saludos y despedidas exactos: conversación directa.
- Peticiones completas de listar cartas prohibidas para un juego identificado: banlist.
- Preguntas completas de cómo ganar para un juego identificado: reglas.

Los mensajes con varias intenciones, nombres de cartas concretas, juegos no reconocidos, contenido multimodal o formas no previstas se delegan al modelo. No se intentan extraer nombres de cartas con expresiones regulares. Si la respuesta del modelo falla, no es JSON válido, propone una ruta desconocida o devuelve argumentos inválidos, el grafo solicita una aclaración. Para la banlist, falta de juego provoca una aclaración; una carta nula significa solicitar la lista. Las investigaciones conservan la pausa de confirmación de gasto ya existente.

La parte determinista no realiza llamadas al modelo, pero el turno completo todavía puede consultar servicios para conocer los juegos disponibles y la ruta de destino puede hacer llamadas propias. Las reglas no garantizan interpretar todas las formas de expresión; ampliar su cobertura exige añadir ejemplos y pruebas.

## Verificación

El 13/12/2026 se ejecutaron pruebas que cubren saludos, reglas, listas de banlist, juegos no conocidos, más de una intención, adjuntos, negaciones, extracción delegada, validación de argumentos y fallo del proveedor. La batería completa pasó: **126 pruebas**.

En una comprobación real del método de decisión, «Hola» y «¿Cómo se gana una partida en Magic?» se resolvieron por reglas con un tiempo mostrado inferior a 0,01 s. La consulta de The One Ring en Modern se delegó a Vertex, que devolvió `banlist`, el juego, la carta y el formato en 6,67 s. Esta comprobación mide solo la decisión del router, no la latencia completa del agente, y un único ejemplo no demuestra la calidad general del clasificador.

## Pendiente

Se necesita un conjunto de evaluación más amplio, con lenguaje natural, conversaciones de varios turnos, cambios de juego, negaciones, peticiones múltiples e imágenes y audio. El modelo puede clasificar mal o no reconocer un cambio de contexto aunque su salida cumpla el esquema. Las decisiones y los errores deberán quedar visibles en LangFuse.
