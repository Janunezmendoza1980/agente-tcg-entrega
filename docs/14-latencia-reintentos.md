# Latencia y reintentos de Vertex

## Diagnóstico

Se revisaron siete trazas previas de LangFuse: una muestra pequeña de preguntas diferentes. Las 12 observaciones de evaluación de diez fragmentos duraron entre 1,64 y 19,93 s; 13 búsquedas de pgvector entre 0,04 y 1,55 s. Las siete llamadas al router duraron entre 4,19 y 16,58 s, y las dos llamadas de banlist por MCP alrededor de 2 s. Las trazas no permiten atribuir causalidad a cada diferencia y no representan percentiles de producción.

El código anterior permitía hasta tres intentos para casi cualquier excepción, incluidos errores de configuración, y podía calcular embeddings de dos reformulaciones antes de saber si necesitaba la segunda. El catálogo de juegos MCP se consultaba en cada turno.

## Cambios

- El cliente Gemini y el cliente de embeddings de Vertex tienen un intento en el SDK; la aplicación controla los reintentos para evitar dos capas no coordinadas. El valor predeterminado de la aplicación es dos intentos con una espera de un segundo; `MAX_INTENTOS_API` permite configurarlo. El timeout por llamada sigue siendo de 30 s por defecto.
- Se reintentan solo 408, 500, 502, 503, 504 y errores de conexión o transporte. Los 400, 401, 403, 404 y 429 se devuelven sin reintento automático. El validador permite hasta dos intentos (un reintento); el router sigue limitado a uno.
- La segunda reformulación solo genera su embedding si sigue haciendo falta. No se ha reducido el número de fragmentos exigidos ni se ha activado un umbral vectorial no validado.
- Si falla la búsqueda correctiva, el CRAG conserva la evidencia disponible, pero avisa en la respuesta de que no pudo completar la búsqueda. La validación se efectúa sobre la respuesta antes de añadir ese aviso.
- La lista de juegos devuelta por MCP se conserva durante 60 s por instancia de servicios; se puede ajustar con `MCP_JUEGOS_CACHE_SEGUNDOS`. Los fallos no se guardan en la caché.
- Los intentos fallidos no aportan datos de tokens al registro local; eso no demuestra que su coste facturable sea cero.

Estos límites son por llamada, no un plazo máximo del turno: un recorrido CRAG puede hacer varias llamadas consecutivas y sigue pudiendo tardar o fallar. Un 429 se comunica sin reintentar; el usuario puede decidir volver a probar más tarde.

## Comparación exploratoria

El 14/12/2026, hora de Madrid, se repitieron tres preguntas del experimento inicial con el mismo conjunto de servicios para la medición posterior. Las respuestas principales coincidieron con las referencias y el validador las marcó como respaldadas.

| Caso | Ejecución inicial | Ejecución posterior |
| --- | ---: | ---: |
| Magic: mano inicial | 33,84 s | 27,14 s |
| Lorcana: lore | 62,92 s | 22,17 s |
| One Piece: mazo vacío | 41,69 s | 32,09 s |

Es una ejecución por caso, con tiempos variables de red y proveedor y distinto estado de caché. No permite atribuir la mejora a un cambio concreto ni establecer una reducción esperada. La evidencia posterior está en `evidencias/latencia-20261213T230803Z.json`; el nombre contiene la hora UTC. No se provocó un 504 real durante esta comparación.

## Verificación y límites

Las pruebas cubren errores no transitorios, reintentos acotados, caducidad y fallos de la caché, cálculo perezoso de embeddings y aviso de búsqueda incompleta. Una prueba con el SDK real y un servidor HTTP local devuelve un 504 seguido de éxito y comprueba que se hacen exactamente dos peticiones. La batería completa pasó con 154 pruebas.

Queda pendiente medir más repeticiones y colas, coste y comportamiento bajo carga; mejorar las llamadas de evaluación de fragmentos sin perder calidad; y valorar un plazo global del turno. Los errores 504 dependen del proveedor y no se pueden considerar eliminados por estos cambios.

## Actualización: 504 durante la validación

La traza `13ef76a65e9de29160f4d9e90a747f1c` mostró que Vertex devolvió 504 al validar una respuesta sobre Ambush tras 27,62 s. El validador utiliza ahora dos intentos como máximo con un segundo de espera solo para errores transitorios (408, 500, 502, 503, 504 y errores de transporte), sin reintentar 429. Si ambos intentos fallan, la respuesta sin verificar sigue sin mostrarse y se explica el fallo técnico. Un rechazo por falta de respaldo recibe un mensaje distinto. Cada fallo se anota en Langfuse con nivel ERROR y tipo/código, sin incluir contenido de usuario. Con el timeout predeterminado de 30 s por llamada, el reintento puede añadir hasta aproximadamente otros 31 s a la fase de validación y generar consumo adicional.

Prueba real desde AWS tras el despliegue: con los fragmentos de Ambush y rescate, el primer intento devolvió 504 a los 29,66 s y el segundo devolvió `respaldada: true`. La ejecución no modificó la conversación del usuario.
